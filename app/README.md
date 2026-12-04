# Dinamic Docs · shell local (T1 + T2)

App de escritorio Tauri (Windows y Linux) que genera los borradores de un
expediente con el motor validado de `proof/`. Sin red, sin PDF, sin hoja de
cálculo. Versión de producción: el formulario acepta datos reales y no muestra
advertencias; los datos viven solo en el equipo del operador.

## Requisitos

Rust + Cargo, Tauri CLI 2 (`cargo tauri`), dependencias de compilación de
Tauri para la plataforma, Python 3 (`python3` en Linux, `python` en Windows) y
LibreOffice Writer en PATH (`libreoffice` / `soffice.exe`). El bundle incluye
el motor y el paquete Python de la app (`engine/`), no Python ni LibreOffice.

## Compilación en Windows

En Windows 10/11 x64, descargá [setup-windows.cmd](../setup-windows.cmd) como
archivo raw (que no termine en `.txt`). Abrí `cmd` en esa carpeta y ejecutá:

```cmd
setup-windows.cmd
```

Necesitás Internet y [winget/App Installer](https://learn.microsoft.com/windows/package-manager/winget/install).
El script comprueba Git, Rustup, Python 3 y LibreOffice e instala lo que falte.
Las instalaciones pueden pedir permisos de administrador. Si una herramienta
recién instalada no aparece, abrí una `cmd` nueva y repetí el comando. No
necesitás Node.js: el frontend es estático.

Si ejecutás el script desde una copia del proyecto, compila esa copia sin
actualizarla. Si lo descargaste suelto, clona `master` en `dinamic-docs` junto al
script o actualiza una copia oficial limpia solo por fast-forward. Para probar
una versión que aún no está en `master`, usá el script desde esa copia completa.

La primera compilación tarda. Tauri imprime las rutas reales del `.exe` (NSIS)
y el `.msi`. El script usa Rust estable x64 MSVC y Tauri CLI 2.13.0, sin cambiar
el toolchain predeterminado ni el `Path` persistente.

- **MSVC o Windows SDK incompleto:** abrí **Visual Studio Installer → Modificar**
  y agregá «Desarrollo para escritorio con C++» y un Windows SDK.
- **Error de WiX (`light.exe`) al generar el MSI:** revisá si está habilitada la
  característica opcional VBScript. Consultá la [guía de Tauri](https://v2.tauri.app/distribute/windows-installer/).
- **Falta WebView2:** instalá el [Evergreen Runtime oficial](https://developer.microsoft.com/microsoft-edge/webview2/).
  Suele venir incluido en Windows 10/11. Consultá los [requisitos de Tauri](https://v2.tauri.app/start/prerequisites/).

**Para usar la app instalada**, el equipo también necesita Python 3 y LibreOffice:
los instaladores no los incluyen. En una `cmd` nueva, comprobá `python --version`
y `where soffice.exe`. Si no se encuentra LibreOffice, agregá solo su carpeta
`program` (por ejemplo `C:\Program Files\LibreOffice\program`) al `Path` del
usuario desde Variables de entorno. No reemplaces las demás entradas ni uses
[`setx`](https://learn.microsoft.com/windows-server/administration/windows-commands/setx),
que puede truncarlas. Llevá también las plantillas y `plantillas-piloto.json`.

## Ejecución

Desde `app/`:

```sh
cargo tauri dev
```

1. Elegí el trámite (Adjudicación o Escrituración).
2. Completá el formulario. Los grupos, etiquetas, obligatorios y reglas de
   disponibilidad provienen de `app/form_schema.py` (única fuente de verdad,
   expuesta a la UI vía `schema_json.py`): obligatorios B, C, M, U, V, W y AP;
   AD/AE/AF se habilitan solo si AC es «Sí»; J, K, AQ y AR no aplican.
   «Guardar borrador» escribe un JSON local; «Abrir borrador» lo recupera.
3. «Generar expediente» pide el catálogo (`plantillas-piloto.json`), la carpeta
   de salida y escribe la revisión con los ODT del trámite. Si falta una
   plantilla o un dato obligatorio, informa el error y no genera a medias.
4. «Abrir carpeta» y «Abrir en Writer» operan sobre lo generado.

## Módulos Python

- `form_schema.py`: contrato del formulario (columnas v1 B–AS, grupos, reglas).
- `adapter.py`: columnas → los 48 marcadores del motor. Paridad probada contra
  el fixture validado; dos diferencias legítimas y documentadas: la cláusula
  del grupo familiar no dice «ficticio», y la carátula es la columna C tal cual
  la carga el operador (el fixture la derivaba).
- `draft.py`: guardar/reabrir el borrador como JSON local.
- `generate.py`: orquesta el motor real (`render`, `next_revision`,
  `history_record`) con los valores del formulario. El historial se clavea por
  el expediente completo que tipeó el operador (con su sufijo `(NI)`/`(VS)`);
  una carpeta del CLI sintético y una de la app no se mezclan.

## Regeneración y acta

Cada expediente vive en su propia carpeta de salida. Generar dos veces con los
mismos datos crea `revision-002` con documentos idénticos, sin duplicar la
entrada del acta ni el registro histórico. Si corregís un dato que NO cambia el
entrada del acta (por ejemplo, el avalúo), regenerás en la misma carpeta. Si
cambiás datos de las personas (aparecen en el acta), la carpeta se rechaza
intacta: usá una carpeta nueva para esa versión del expediente.

## Tests

Desde la raíz del repositorio (solo biblioteca estándar):

```sh
python3 -B -m unittest discover -s app/tests -p 'test_*.py'
```

- `test_adapter.py`: paridad contra el fixture del motor (singular, plural y
  escrituración), validación de obligatorios/reglas, roundtrip del borrador y
  diferencial completo contra el CLI: `generate.py` reproduce la salida del
  motor cláusula por cláusula, con la única salvedad de la cláusula del grupo
  familiar y del rótulo de borrador.
- `test_bridge.py`: el puente T1 fijo sigue siendo byte-idéntico al CLI.
- `proof/test_adjudicacion.py`: 24 tests del motor, sin cambios.

Nota: el `estado` dentro de `historial.json` conserva el rótulo sintético del
motor («BORRADOR SINTÉTICO») por compatibilidad con `next_revision`; es un
archivo interno, no contenido de los documentos. Pendiente para una tarea del
motor.
