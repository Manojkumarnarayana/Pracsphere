//! PracBridge desktop shell. Thin by design (accepted exception, repo-root CLAUDE.md): one window, one webview
//! (Vite + React UI), a tray icon, start at sign-in, one running copy. Rust only starts and stops the local
//! PracBridge agent process (Python) and reports its state and log tail. No Tally, sync, database or PracSphere API
//! logic here: the agent does that, and the UI talks to the agent's loopback API itself.

pub mod agent;
pub mod service;

use agent::AgentState;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, TrayIconBuilder, TrayIconEvent};
use tauri::{Manager, RunEvent, WindowEvent};

#[tauri::command]
fn agent_mode() -> String {
    agent::mode()
}

#[tauri::command]
fn agent_start(state: tauri::State<'_, AgentState>, key: String, port: u16) -> Result<u32, String> {
    if service::status().running {
        return Err("PracBridge runs as a Windows service on this PC; the window attaches to it".into());
    }
    state.start(&key, port)
}

#[tauri::command]
fn agent_stop(state: tauri::State<'_, AgentState>) {
    state.stop();
}

#[tauri::command]
fn agent_running(state: tauri::State<'_, AgentState>) -> bool {
    state.running()
}

#[tauri::command]
fn agent_log_tail(lines: usize) -> String {
    if service::status().running {
        return service::log_tail(lines.min(400));
    }
    agent::log_tail(lines.min(400))
}

#[tauri::command]
fn agent_version() -> Option<String> {
    agent::version()
}

#[tauri::command]
fn service_status() -> service::ServiceStatus {
    service::status()
}

#[tauri::command]
fn service_key() -> Result<String, String> {
    service::key()
}

/// Install (or update) the Windows service: stops this window's own agent first (one agent per PC).
#[tauri::command]
async fn service_install(state: tauri::State<'_, AgentState>) -> Result<service::ServiceStatus, String> {
    state.stop();
    tauri::async_runtime::spawn_blocking(|| service::run_elevated("install")).await.map_err(|e| e.to_string())?
}

#[tauri::command]
async fn service_remove() -> Result<service::ServiceStatus, String> {
    tauri::async_runtime::spawn_blocking(|| service::run_elevated("remove")).await.map_err(|e| e.to_string())?
}

fn show_main(app: &tauri::AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.show();
        let _ = w.unminimize();
        let _ = w.set_focus();
    }
}

pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| show_main(app)))
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .plugin(tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, Some(vec!["--hidden"])))
        .manage(AgentState::default())
        .invoke_handler(tauri::generate_handler![
            agent_mode,
            agent_start,
            agent_stop,
            agent_running,
            agent_log_tail,
            agent_version,
            service_status,
            service_key,
            service_install,
            service_remove
        ])
        .setup(|app| {
            let open = MenuItem::with_id(app, "open", "Open PracBridge", true, None::<&str>)?;
            // As a service the agent keeps syncing after the window quits; otherwise quitting stops it.
            let quit_label = if service::status().running { "Quit (the service keeps syncing)" } else { "Quit (stops syncing)" };
            let quit = MenuItem::with_id(app, "quit", quit_label, true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &quit])?;
            TrayIconBuilder::with_id("main")
                .icon(app.default_window_icon().cloned().expect("app icon"))
                .tooltip("PracBridge")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, e| match e.id.as_ref() {
                    "open" => show_main(app),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, e| {
                    if let TrayIconEvent::Click { button: MouseButton::Left, .. } = e {
                        show_main(tray.app_handle());
                    }
                })
                .build(app)?;
            // Started at Windows sign-in: stay in the tray until the user opens the window.
            if std::env::args().any(|a| a == "--hidden") {
                if let Some(w) = app.get_webview_window("main") {
                    let _ = w.hide();
                }
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            // Closing the window keeps syncing in the tray; "Quit" in the tray menu really exits.
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building PracBridge");

    app.run(|handle, event| {
        // The agent must not outlive the app.
        if let RunEvent::Exit = event {
            if let Some(state) = handle.try_state::<AgentState>() {
                state.stop();
            }
        }
    });
}
