import flet as ft
from tables import DataTableWithControls, RecogidasTable, LocalizacionesTab
from utils import extract_directions_info, assign_zones_and_sort, build_dataframe_from_pdf, DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES
import pandas as pd
from pathlib import Path
from datetime import datetime
import shutil
import os
import asyncio
from login import LoginPage
from dotenv import load_dotenv

# Configuración inicial
DIRECTIONS_PATH = Path("direcciones.json")
LOCALIZACIONES_DIR = Path("localizaciones")
LOCALIZACIONES_FILE = LOCALIZACIONES_DIR / "localizaciones.json"
IMAGENES_DIR = LOCALIZACIONES_DIR / "imagenes"

# Asegurarse de que los directorios necesarios existan
LOCALIZACIONES_DIR.mkdir(exist_ok=True)
IMAGENES_DIR.mkdir(exist_ok=True)

class DeliveryApp(ft.View):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.page = page
        self.route = "/app"
        self.title = "Panel de reparto"
        self.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        self.vertical_alignment = ft.MainAxisAlignment.START
        self.padding = 20
        self.page.delivery_path = None
        self.df = pd.DataFrame()
        self.data_table_instance = None
        
        global DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES
        DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES = extract_directions_info(DIRECTIONS_PATH)
        
        recogidas_statuses = [s for s in STATUSES if s != "Entregado"]
        recogidas_statuses.append("Recogido")
        self.recogidas_table = RecogidasTable(self.page, recogidas_statuses, self.update_recogidas_tab_color)
        
        self.pdf_picker = ft.FilePicker(on_result=self.handle_file_picked, on_upload=self.on_upload_progress)
        self.page.overlay.append(self.pdf_picker)
        self.page.snack_bar = ft.SnackBar(content=ft.Text("✅ Acción realizada"), duration=2000)
        self.loading_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Cargando..."),
            content=ft.ProgressBar()
        )
        self.page.overlay.append(self.loading_dialog)


        self.table_container = ft.Container(
            content=ft.Column(controls=[], expand=True),
            visible=False
        )

        self.exit_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("¿Qué deseas hacer?"),
            actions=[
                ft.TextButton("Cancelar", on_click=self.close_dialog),
                ft.TextButton("Salir sin guardar", on_click=self.exit_without_saving),
                ft.TextButton("Salir y guardar", on_click=self.save_and_exit)
            ],
            actions_alignment=ft.MainAxisAlignment.END
        )
        self.page.overlay.append(self.exit_dialog)
        
        self.localizaciones_tab_content = LocalizacionesTab(self.page)

        self.setup_ui()
        self.update_recogidas_tab_color()

        self.page.on_window_event = self.on_window_event
        self.page.window_prevent_close = True
        
    def update_recogidas_tab_color(self):
        if hasattr(self, 'recogidas_tab') and self.recogidas_table.are_all_statuses_final():
            self.recogidas_tab.text = "✅ RECOGIDAS"
            self.recogidas_tab.icon = ft.Icons.CHECK_CIRCLE
        else:
            self.recogidas_tab.text = "RECOGIDAS"
            self.recogidas_tab.icon = None
        self.page.update()

    def setup_ui(self):
        self.controls.clear()
        
        select_pdf_button = ft.ElevatedButton(
            "Seleccionar PDF",
            icon=ft.Icons.FILE_OPEN,
            on_click=lambda _: self.pdf_picker.pick_files(allowed_extensions=["pdf"]),
            height=60
        )
        exit_button = ft.ElevatedButton(
            "SALIR",
            on_click=self.show_exit_dialog,
            height=60,
            style=ft.ButtonStyle(bgcolor=ft.Colors.RED_200)
        )
        
        self.recogidas_tab = ft.Tab(
            text="RECOGIDAS",
            content=ft.Container(
                content=self.recogidas_table,
                padding=ft.padding.only(top=20)
            )
        )
        
        self.localizaciones_tab = ft.Tab(
            text="LOCALIZACIONES",
            content=ft.Container(
                content=self.localizaciones_tab_content,
                padding=ft.padding.only(top=20)
            )
        )

        main_layout = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Text("PANEL DE REPARTO", size=24, weight=ft.FontWeight.BOLD),
                        select_pdf_button,
                        exit_button,
                    ],
                    alignment=ft.MainAxisAlignment.START,
                    spacing=20
                ),
                ft.Tabs(
                    selected_index=0,
                    animation_duration=300,
                    expand=1,
                    tabs=[
                        ft.Tab(
                            text="ENTREGAS",
                            content=ft.Container(
                                content=self.table_container,
                                padding=ft.padding.only(top=20)
                            )
                        ),
                        self.recogidas_tab,
                        self.localizaciones_tab,
                    ],
                )
            ],
            spacing=20
        )
        self.controls.append(main_layout)
        self.page.update()

    def show_exit_dialog(self, e):
        print("DEBUG: show_exit_dialog() llamado.")
        self.exit_dialog.open = True
        self.page.update()

    def close_dialog(self, e):
        print("DEBUG: close_dialog() llamado.")
        self.exit_dialog.open = False
        self.page.update()

    def exit_without_saving(self, e):
        print("DEBUG: exit_without_saving() llamado.")
        self.exit_dialog.open = False
        self.page.client_storage.remove("user_authenticated")
        self.page.views.clear()
        self.page.go("/")

    def save_and_exit(self, e):
        print("DEBUG: save_and_exit() llamado.")
        now = datetime.now()
        backup_dir = Path("uploads") / "backups" / now.strftime("%Y") / now.strftime("%m")
        backup_dir.mkdir(parents=True, exist_ok=True)
        date_str = now.strftime("%Y_%m_%d")

        if self.data_table_instance:
            reparto_path = backup_dir / f"reparto_backup_{date_str}.csv"
            self.data_table_instance.df.to_csv(reparto_path, index=False)
            print(f"DEBUG: Datos de entregas guardados en {reparto_path}")
        
        if self.recogidas_table:
            recogidas_path = backup_dir / f"recogidas_backup_{date_str}.csv"
            self.recogidas_table.df.to_csv(recogidas_path, index=False)
            print(f"DEBUG: Datos de recogidas guardados en {recogidas_path}")
            
        self.exit_dialog.open = False
        self.page.client_storage.remove("user_authenticated")
        self.page.views.clear()
        self.page.go("/")

    def show_loading(self, message):
        self.loading_dialog.title.value = message
        self.loading_dialog.open = True
        self.page.update()

    def hide_loading(self):
        self.loading_dialog.open = False
        self.page.update()
    
    def mostrar_mensaje_barra(self, mensaje, exito=True):
        if exito:
            self.page.snack_bar.content = ft.Text(f"✅ {mensaje}")
        else:
            self.page.snack_bar.content = ft.Text(f"🚨 {mensaje}")
        self.page.snack_bar.open = True
        self.page.update()

    async def handle_file_picked(self, e: ft.FilePickerResultEvent):
        print("DEBUG: 🚀 Función handle_file_picked() llamada.")
        if not e.files:
            print("DEBUG: ❌ Selección de archivo cancelada o sin archivo.")
            self.mostrar_mensaje_barra("Selección de archivo cancelada.", exito=False)
            return
        
        file = e.files[0]
        file_name = file.name
        
        self.show_loading(f"Subiendo y procesando PDF: {file_name}")
        print(f"DEBUG: ➡️ Intentando subir el archivo '{file_name}' al servidor...")
        
        try:
            upload_url = self.page.get_upload_url(file_name, 600)
            if upload_url is None:
                raise Exception("No se pudo obtener la URL de subida. Verifica la configuración del servidor.")
            
            await self.pdf_picker.upload([ft.FilePickerUploadFile(file_name, upload_url=upload_url)])

        except Exception as ex:
            self.hide_loading()
            error_msg = f"Error al obtener la URL de subida o al subir el archivo: {ex}"
            print(f"DEBUG: 🚨 {error_msg}")
            self.mostrar_mensaje_barra(error_msg, exito=False)

    def on_upload_progress(self, e: ft.FilePickerUploadEvent):
        print(f"DEBUG: 🔄 Subida en progreso: {e.file_name} - {e.progress:.2%}")
        if e.progress == 1.0:
            print(f"DEBUG: ✅ Subida completada para {e.file_name}.")
            self.cargar_pdf_desde_servidor(e.file_name)

    def cargar_pdf_desde_servidor(self, file_name):
        print("DEBUG: ➡️ Procesando PDF desde el servidor...")
        try:
            destination_dir = Path("uploads")
            file_path = destination_dir / file_name

            now = datetime.now()
            year = now.strftime("%Y")
            month = now.strftime("%m")
            backup_dir = Path("uploads") / "pdfs" / year / month
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup_path = backup_dir / file_path.name

            shutil.move(file_path, backup_path)
            
            self.page.delivery_path = backup_path
            self.recargar_tabla()
            
            self.hide_loading()
            self.mostrar_mensaje_barra(f"PDF procesado y tabla actualizada. Archivo: {file_name}")
        
        except Exception as ex:
            self.hide_loading()
            error_message = f"Error al procesar el archivo subido: {ex}"
            print(f"DEBUG: 🚨 {error_message}")
            self.mostrar_mensaje_barra(error_message, exito=False)

    def recargar_tabla(self):
        print("DEBUG: 🔄 Función recargar_tabla() llamada.")
        global DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES
        DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES = extract_directions_info(DIRECTIONS_PATH)
        
        self.df = build_dataframe_from_pdf(self.page.delivery_path)
        
        if self.df.empty:
            print("DEBUG: ⚠️ El DataFrame está vacío. No se cargará ninguna tabla.")
            self.table_container.visible = False
            self.page.update()
            return
        
        self.df = assign_zones_and_sort(self.df)
        print(f"DEBUG: ✅ Cargando la tabla con {len(self.df)} filas.")
        self.data_table_instance = DataTableWithControls(self.df, ZONE_COLORS, STATUSES, self.page)
        self.table_container.content.controls.clear()
        self.table_container.content.controls.append(self.data_table_instance)
        self.table_container.visible = True
        self.page.update()
        print("DEBUG: ✅ La tabla debería ser visible y estar actualizada.")
        
    async def sort_table_async(self, e):
        self.show_loading("Reordenando tabla...")
        self.data_table_instance.df = assign_zones_and_sort(self.data_table_instance.df)
        self.data_table_instance.update_table()
        self.hide_loading()

    def on_window_event(self, e):
        print(f"DEBUG: Evento de ventana recibido: {e.data}")
        if e.data == "close":
            self.show_exit_dialog(e)

def main(page: ft.Page):
    print("DEBUG: main() iniciado.")
    page.title = "Panel de Reparto"
    page.padding = 0
    
    def on_login_success():
        print("DEBUG: on_login_success() llamado. Redirigiendo a /app.")
        page.views.clear()
        page.go("/app")
        page.update()

    def route_change(e):
        print(f"DEBUG: route_change() llamado. Ruta actual: {page.route}")
        
        page.views.clear()
        
        if page.route == "/app":
            print("DEBUG: Ruta es /app. Verificando autenticación.")
            if page.client_storage.get("user_authenticated") == "true":
                print("DEBUG: Usuario autenticado. Mostrando DeliveryApp.")
                page.views.append(DeliveryApp(page))
            else:
                print("DEBUG: Usuario NO autenticado. Redirigiendo a /.")
                page.go("/")
        else: # Ruta es "/" o cualquier otra
            print("DEBUG: Ruta es /. Mostrando LoginPage.")
            page.views.append(LoginPage(page, on_login_success))
        
        page.update()
    
    page.on_route_change = route_change
    
    print("DEBUG: Comprobación inicial de autenticación al iniciar la app.")
    if page.client_storage.get("user_authenticated") == "true":
        print("DEBUG: Sesión activa. yendo a /app.")
        page.go("/app")
    else:
        print("DEBUG: No hay sesión. yendo a /.")
        page.go("/")
    

if __name__ == "__main__":
    load_dotenv()
    ft.app(target=main, view=ft.WEB_BROWSER, port=int(os.environ.get("PORT", 8080)), upload_dir="uploads")