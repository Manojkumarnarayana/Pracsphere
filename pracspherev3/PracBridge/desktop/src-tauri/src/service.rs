//! Windows service mode (agent `service.py`): the agent runs as the `PracBridgeAgent` service so Tally keeps syncing
//! when nobody is signed in. The window then does not start its own agent; it attaches to the service with the key the
//! service writes to `%PROGRAMDATA%\PracBridge\ui\ui.key` (readable only by SYSTEM, Administrators and the users named
//! at install). Installing and removing need Administrator rights, so they run the agent elevated through UAC.
//! No sync or business logic here.

use std::path::PathBuf;
use std::process::{Command, Stdio};

use crate::agent::{self, Launch};

pub const SERVICE_NAME: &str = "PracBridgeAgent";

#[derive(serde::Serialize, Clone, Debug, PartialEq)]
pub struct ServiceStatus {
    pub installed: bool,
    pub running: bool,
    pub state: String,
}

/// `sc query` output -> status. Windows does not translate the state names (RUNNING, STOPPED ...).
pub fn parse_query(out: &str) -> ServiceStatus {
    const NAMES: [&str; 7] = ["STOPPED", "START_PENDING", "STOP_PENDING", "RUNNING", "CONTINUE_PENDING", "PAUSE_PENDING", "PAUSED"];
    for name in NAMES {
        for line in out.lines() {
            if let Some((_, rhs)) = line.split_once(':') {
                if rhs.split_whitespace().any(|w| w == name) {
                    return ServiceStatus { installed: true, running: name == "RUNNING", state: name.to_lowercase() };
                }
            }
        }
    }
    ServiceStatus { installed: false, running: false, state: "not installed".into() }
}

pub fn status() -> ServiceStatus {
    if !cfg!(windows) {
        return ServiceStatus { installed: false, running: false, state: "not on Windows".into() };
    }
    let mut cmd = Command::new("sc.exe");
    cmd.args(["query", SERVICE_NAME]).stdin(Stdio::null());
    no_window(&mut cmd);
    match cmd.output() {
        Ok(o) if o.status.success() => parse_query(&String::from_utf8_lossy(&o.stdout)),
        _ => ServiceStatus { installed: false, running: false, state: "not installed".into() },
    }
}

fn program_data() -> PathBuf {
    std::env::var_os("PROGRAMDATA").map(PathBuf::from).unwrap_or_else(|| PathBuf::from(r"C:\ProgramData"))
}

pub fn ui_dir() -> PathBuf {
    program_data().join("PracBridge").join("ui")
}

/// The key the running service accepts. Fails when this user was not named at install (no read access).
pub fn key() -> Result<String, String> {
    let k = std::fs::read_to_string(ui_dir().join("ui.key"))
        .map_err(|e| format!("cannot read the service key (was PracBridge set up as a service by another user?): {e}"))?;
    let k = k.trim().to_string();
    if k.len() < 24 || !k.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_') {
        return Err("the service key file is not valid; restart the PracBridgeAgent service".into());
    }
    Ok(k)
}

pub fn log_tail(lines: usize) -> String {
    agent::tail_of(&std::fs::read_to_string(ui_dir().join("agent.log")).unwrap_or_default(), lines)
}

/// PowerShell single-quoted literal.
pub fn ps_quote(s: &str) -> String {
    format!("'{}'", s.replace('\'', "''"))
}

/// The elevated command: `Start-Process <exe> -ArgumentList ... -Verb RunAs -Wait`, exit code passed back.
pub fn elevated_script(exe: &str, args: &[String]) -> String {
    let list = args.iter().map(|a| ps_quote(&format!("\"{a}\""))).collect::<Vec<_>>().join(",");
    format!(
        "$p = Start-Process -FilePath {} -ArgumentList {} -Verb RunAs -Wait -PassThru -WindowStyle Hidden; exit $p.ExitCode",
        ps_quote(exe),
        list
    )
}

fn current_user() -> String {
    let user = std::env::var("USERNAME").unwrap_or_default();
    match std::env::var("USERDOMAIN") {
        Ok(d) if !d.is_empty() => format!("{d}\\{user}"),
        _ => user,
    }
}

/// Run `pracbridge-agent service <action>` as Administrator. Windows shows the UAC prompt.
pub fn run_elevated(action: &str) -> Result<ServiceStatus, String> {
    if !cfg!(windows) {
        return Err("Windows service mode is for Windows only".into());
    }
    let launch = agent::find().ok_or_else(|| "the PracBridge agent was not found next to the app".to_string())?;
    let (exe, mut args): (PathBuf, Vec<String>) = match launch {
        Launch::Bundled(exe) => (exe, vec![]),
        Launch::Dev(dir) => (agent::venv_python(&dir), vec![dir.join("run_agent.py").display().to_string()]),
    };
    args.extend(["service".to_string(), action.to_string()]);
    if action == "install" {
        args.extend(["--ui-user".to_string(), current_user()]);
    }
    let mut cmd = Command::new("powershell.exe");
    cmd.args(["-NoProfile", "-NonInteractive", "-Command", &elevated_script(&exe.display().to_string(), &args)])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::piped());
    no_window(&mut cmd);
    let out = cmd.output().map_err(|e| format!("cannot ask Windows for Administrator rights: {e}"))?;
    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        return Err(if err.contains("canceled") || err.contains("cancelled") {
            "Windows did not get Administrator approval; nothing changed".into()
        } else {
            format!("service {action} failed (exit {:?}). {}", out.status.code(), err.trim())
        });
    }
    Ok(status())
}

#[cfg(windows)]
fn no_window(cmd: &mut Command) {
    use std::os::windows::process::CommandExt;
    cmd.creation_flags(0x0800_0000);
}

#[cfg(not(windows))]
fn no_window(_cmd: &mut Command) {}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_sc_query() {
        let running = "SERVICE_NAME: PracBridgeAgent\n        TYPE               : 10  WIN32_OWN_PROCESS\n        STATE              : 4  RUNNING\n";
        assert_eq!(parse_query(running), ServiceStatus { installed: true, running: true, state: "running".into() });
        assert!(!parse_query("        STATUS             : 1  STOPPED\n").running);
        assert!(!parse_query("[SC] OpenService FAILED 1060").installed);
    }

    #[test]
    fn quotes_for_powershell() {
        assert_eq!(ps_quote("O'Brien"), "'O''Brien'");
        let s = elevated_script(r"C:\App\pracbridge-agent.exe", &["service".into(), "install".into(), "--ui-user".into(), r"PC\O'Brien".into()]);
        assert!(s.starts_with(r"$p = Start-Process -FilePath 'C:\App\pracbridge-agent.exe' -ArgumentList '"));
        assert!(s.contains(r#"'"PC\O''Brien"'"#) && s.contains("-Verb RunAs -Wait"));
    }
}
