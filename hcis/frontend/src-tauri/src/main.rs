#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

/// HCIS desktop shell.
///
/// The UI talks to the FastAPI backend over http://127.0.0.1:8765. The NSIS package
/// deliberately ships no backend (`bundle.resources` / `bundle.externalBin` are empty),
/// so the window only loads the bundled dist/ and lets the frontend reach the local API;
/// if nothing is listening the UI shows BACKEND_UNREACHABLE. See docs/INSTALL_AND_RUN.md §3.
fn main() {
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("error while running HCIS");
}
