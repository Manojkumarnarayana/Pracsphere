//! Start and stop the local PracBridge agent (`pracbridge-agent serve`), which syncs Tally with PracBridge and serves
//! a loopback API for the window. The window is its only client: 127.0.0.1 only, a random per-launch key supplied by
//! the UI and passed in the environment, never written to disk.
//!
//! Which agent runs (`mode`):
//! * `bundled`: `pracbridge-agent.exe` next to `PracBridge.exe` (Tauri sidecar built by `scripts/build-agent.ps1`).
//! * `dev:<dir>`: `PRACBRIDGE_AGENT_DIR` (or the repo checkout) with a `.venv`; runs `python -m pracbridge_agent serve`.
//! * `missing`: neither found.

use std::fs::{self, File, OpenOptions};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

const DEFAULT_DEV_DIR: &str = r"D:\pracspherev3\PracBridge\agent";
const MIN_KEY_LEN: usize = 24;

#[derive(Default)]
pub struct AgentState {
    child: Mutex<Option<Child>>,
}

pub enum Launch {
    Bundled(PathBuf),
    Dev(PathBuf),
}

impl AgentState {
    pub fn start(&self, key: &str, port: u16) -> Result<u32, String> {
        check_key(key)?;
        if port < 1024 {
            return Err("port must be 1024 or higher".into());
        }
        let launch = find().ok_or_else(|| "the PracBridge agent was not found next to the app".to_string())?;
        let mut guard = self.child.lock().map_err(|_| "agent state poisoned".to_string())?;
        if let Some(child) = guard.as_mut() {
            if matches!(child.try_wait(), Ok(None)) {
                return Err("the agent is already running".into());
            }
        }
        let log = open_log().map_err(|e| format!("cannot open the agent log: {e}"))?;
        let log_err = log.try_clone().map_err(|e| e.to_string())?;
        let mut cmd = command(&launch);
        cmd.env("PRACBRIDGE_UI_KEY", key)
            .env("PRACBRIDGE_UI_PORT", port.to_string())
            .stdin(Stdio::null())
            .stdout(Stdio::from(log))
            .stderr(Stdio::from(log_err));
        hide_window(&mut cmd);
        let child = cmd.spawn().map_err(|e| format!("cannot start the agent: {e}"))?;
        let pid = child.id();
        *guard = Some(child);
        Ok(pid)
    }

    pub fn stop(&self) {
        let Ok(mut guard) = self.child.lock() else { return };
        if let Some(mut child) = guard.take() {
            kill_tree(&mut child);
        }
    }

    pub fn running(&self) -> bool {
        let Ok(mut guard) = self.child.lock() else { return false };
        match guard.as_mut() {
            Some(child) => matches!(child.try_wait(), Ok(None)),
            None => false,
        }
    }
}

fn sidecar_name() -> &'static str {
    if cfg!(windows) {
        "pracbridge-agent.exe"
    } else {
        "pracbridge-agent"
    }
}

pub fn is_dev_dir(p: &Path) -> bool {
    p.join("pracbridge_agent").join("__main__.py").is_file() && venv_python(p).is_file()
}

pub fn venv_python(dir: &Path) -> PathBuf {
    if cfg!(windows) {
        dir.join(".venv").join("Scripts").join("python.exe")
    } else {
        dir.join(".venv").join("bin").join("python")
    }
}

pub fn find() -> Option<Launch> {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            let side = dir.join(sidecar_name());
            if side.is_file() {
                return Some(Launch::Bundled(side));
            }
        }
    }
    let dev = std::env::var("PRACBRIDGE_AGENT_DIR").map(PathBuf::from).unwrap_or_else(|_| PathBuf::from(DEFAULT_DEV_DIR));
    is_dev_dir(&dev).then_some(Launch::Dev(dev))
}

/// `pracbridge-agent version`: the agent this app carries (compared with the one the service runs).
pub fn version() -> Option<String> {
    let launch = find()?;
    let mut cmd = match &launch {
        Launch::Bundled(exe) => Command::new(exe),
        Launch::Dev(dir) => {
            let mut c = Command::new(venv_python(dir));
            c.current_dir(dir).args(["-m", "pracbridge_agent"]);
            c
        }
    };
    cmd.arg("version").stdin(Stdio::null()).stderr(Stdio::null());
    hide_window(&mut cmd);
    let out = cmd.output().ok()?;
    out.status.success().then(|| String::from_utf8_lossy(&out.stdout).trim().to_string())
}

pub fn mode() -> String {
    match find() {
        Some(Launch::Bundled(_)) => "bundled".into(),
        Some(Launch::Dev(d)) => format!("dev:{}", d.display()),
        None => "missing".into(),
    }
}

fn command(launch: &Launch) -> Command {
    match launch {
        Launch::Bundled(exe) => {
            let mut c = Command::new(exe);
            c.arg("serve");
            c
        }
        Launch::Dev(dir) => {
            let mut c = Command::new(venv_python(dir));
            c.current_dir(dir).args(["-m", "pracbridge_agent", "serve"]);
            c
        }
    }
}

fn check_key(key: &str) -> Result<(), String> {
    if key.len() < MIN_KEY_LEN || !key.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_') {
        return Err(format!("the UI key must be at least {MIN_KEY_LEN} letters, digits, '-' or '_'"));
    }
    Ok(())
}

#[cfg(windows)]
fn hide_window(cmd: &mut Command) {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    cmd.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(windows))]
fn hide_window(_cmd: &mut Command) {}

#[cfg(windows)]
fn kill_tree(child: &mut Child) {
    use std::os::windows::process::CommandExt;
    let _ = Command::new("taskkill")
        .args(["/PID", &child.id().to_string(), "/T", "/F"])
        .creation_flags(0x0800_0000)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
    let _ = child.wait();
}

#[cfg(not(windows))]
fn kill_tree(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}

pub fn log_path() -> PathBuf {
    let base = std::env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local").join("share")))
        .unwrap_or_else(std::env::temp_dir);
    base.join("PracBridge").join("agent-process.log")
}

fn open_log() -> std::io::Result<File> {
    let p = log_path();
    if let Some(parent) = p.parent() {
        fs::create_dir_all(parent)?;
    }
    // Truncate per launch: the log holds the current run only.
    OpenOptions::new().create(true).write(true).truncate(true).open(p)
}

pub fn log_tail(lines: usize) -> String {
    tail_of(&fs::read_to_string(log_path()).unwrap_or_default(), lines)
}

pub fn tail_of(text: &str, lines: usize) -> String {
    let all: Vec<&str> = text.lines().collect();
    all[all.len().saturating_sub(lines)..].join("\n")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn key_rules() {
        assert!(check_key("short").is_err());
        assert!(check_key("abcdefghijklmnopqrstuvwxyz0123").is_ok());
        assert!(check_key("abcdefghijklmnopqrstuvw xyz0123").is_err());
        assert!(check_key("abcdefghijklmnopqrstuvwxyz0123;").is_err());
    }

    #[test]
    fn dev_dir_needs_package_and_venv() {
        let t = tempfile::tempdir().unwrap();
        assert!(!is_dev_dir(t.path()));
        fs::create_dir_all(t.path().join("pracbridge_agent")).unwrap();
        fs::write(t.path().join("pracbridge_agent").join("__main__.py"), "").unwrap();
        assert!(!is_dev_dir(t.path()));
        let py = venv_python(t.path());
        fs::create_dir_all(py.parent().unwrap()).unwrap();
        fs::write(&py, "").unwrap();
        assert!(is_dev_dir(t.path()));
    }

    #[test]
    fn tail_keeps_last_lines() {
        assert_eq!(tail_of("a\nb\nc\nd", 2), "c\nd");
        assert_eq!(tail_of("", 3), "");
    }

    #[test]
    fn not_running_before_start() {
        assert!(!AgentState::default().running());
    }
}
