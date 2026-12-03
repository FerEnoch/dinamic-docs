use std::{path::PathBuf, process::Command, sync::Mutex, time::SystemTime};
use tauri::Manager;

#[derive(Default)]
struct Output(Mutex<Option<(PathBuf, PathBuf)>>);

fn python() -> &'static str {
    if cfg!(windows) { "python" } else { "python3" }
}

fn pick_catalog() -> Result<PathBuf, String> {
    rfd::FileDialog::new().set_title("Elegí plantillas-piloto.json")
        .add_filter("Catálogo JSON", &["json"]).pick_file()
        .ok_or_else(|| "Selección de catálogo cancelada".into())
}

fn pick_output() -> Result<PathBuf, String> {
    rfd::FileDialog::new().set_title("Elegí la carpeta de salida")
        .pick_folder().ok_or_else(|| "Selección de carpeta cancelada".into())
}

#[tauri::command]
fn schema(app: tauri::AppHandle) -> Result<String, String> {
    let resource = app.path().resource_dir().map_err(|e| e.to_string())?.join("engine");
    let result = Command::new(python()).env("PYTHONUTF8", "1").arg("-B")
        .arg(resource.join("schema_json.py")).output()
        .map_err(|e| format!("No se pudo ejecutar Python: {e}"))?;
    if !result.status.success() {
        return Err(format!("No se pudo leer el esquema del formulario:\n{}",
                           String::from_utf8_lossy(&result.stderr)));
    }
    Ok(String::from_utf8_lossy(&result.stdout).trim().to_string())
}

#[tauri::command]
async fn generate_from_form(app: tauri::AppHandle, state: tauri::State<'_, Output>,
                            form: serde_json::Value) -> Result<String, String> {
    *state.0.lock().map_err(|e| e.to_string())? = None;
    let catalog = pick_catalog()?;
    let output = pick_output()?;
    let resource = app.path().resource_dir().map_err(|e| e.to_string())?.join("engine");
    let stamp = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH)
        .map_err(|e| e.to_string())?.as_nanos();
    let data = std::env::temp_dir().join(format!("dinamic-docs-form-{stamp}.json"));
    std::fs::write(&data, serde_json::to_string(&form).map_err(|e| e.to_string())?)
        .map_err(|e| format!("No se pudo escribir el borrador temporal: {e}"))?;
    let result = Command::new(python()).env("PYTHONUTF8", "1").arg("-B")
        .arg(resource.join("app").join("generate.py"))
        .arg("--data").arg(&data).arg("--catalog").arg(&catalog).arg("--output").arg(&output)
        .output().map_err(|e| format!("No se pudo ejecutar Python: {e}"));
    let _ = std::fs::remove_file(&data);
    let result = result?;
    let stdout = String::from_utf8_lossy(&result.stdout).into_owned();
    let stderr = String::from_utf8_lossy(&result.stderr).into_owned();
    if !result.status.success() {
        return Err(format!("No se generó el expediente:\n{stderr}{stdout}"));
    }
    let revision = stdout.lines().find_map(|line| line.strip_prefix("Revisión: "))
        .ok_or("El motor no informó la revisión generada")?;
    let document = PathBuf::from(revision).join("informe.odt");
    *state.0.lock().map_err(|e| e.to_string())? = Some((output, document));
    Ok(format!("{stdout}Abrir en Writer abre el informe de la revisión."))
}

#[tauri::command]
fn save_draft(form: serde_json::Value) -> Result<String, String> {
    let path = rfd::FileDialog::new().set_title("Guardar borrador del expediente")
        .add_filter("Borrador JSON", &["json"]).set_file_name("borrador.json").save_file()
        .ok_or_else(|| "Guardado cancelado".to_string())?;
    let text = serde_json::to_string_pretty(&form).map_err(|e| e.to_string())?;
    std::fs::write(&path, text + "\n").map_err(|e| format!("No se pudo guardar: {e}"))?;
    Ok(path.display().to_string())
}

#[tauri::command]
fn load_draft() -> Result<serde_json::Value, String> {
    let path = rfd::FileDialog::new().set_title("Abrir borrador del expediente")
        .add_filter("Borrador JSON", &["json"]).pick_file()
        .ok_or_else(|| "Apertura cancelada".to_string())?;
    let text = std::fs::read_to_string(&path).map_err(|e| format!("No se pudo leer: {e}"))?;
    serde_json::from_str(&text).map_err(|e| format!("No es un borrador válido: {e}"))
}

#[tauri::command]
fn open_folder(state: tauri::State<'_, Output>) -> Result<(), String> {
    let guard = state.0.lock().map_err(|e| e.to_string())?;
    let (folder, _) = guard.as_ref().ok_or("Primero generá los documentos")?;
    let program = if cfg!(windows) { "explorer" } else { "xdg-open" };
    Command::new(program).arg(folder).spawn().map_err(|e| format!("No se pudo abrir la carpeta: {e}"))?;
    Ok(())
}

#[tauri::command]
fn open_writer(state: tauri::State<'_, Output>) -> Result<(), String> {
    let guard = state.0.lock().map_err(|e| e.to_string())?;
    let (_, document) = guard.as_ref().ok_or("Primero generá los documentos")?;
    let program = if cfg!(windows) { "soffice.exe" } else { "libreoffice" };
    Command::new(program).arg("--writer").arg(document).spawn()
        .map_err(|e| format!("No se pudo abrir Writer (¿está en PATH?): {e}"))?;
    Ok(())
}

fn main() {
    tauri::Builder::default()
        .manage(Output::default())
        .invoke_handler(tauri::generate_handler![
            schema, generate_from_form, save_draft, load_draft, open_folder, open_writer])
        .run(tauri::generate_context!())
        .expect("error al iniciar Tauri");
}
