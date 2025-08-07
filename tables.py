import flet as ft
import pandas as pd
import json
import shutil
from pathlib import Path
from urllib.parse import quote

# Importaciones de utilidades
from utils import assign_zone, assign_zones_and_sort, DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES

# Variables globales para la configuración de archivos
LOCALIZACIONES_DIR = Path("localizaciones")
LOCALIZACIONES_FILE = LOCALIZACIONES_DIR / "localizaciones.json"
IMAGENES_DIR = LOCALIZACIONES_DIR / "imagenes"

class DataTableWithControls(ft.Column):
    def __init__(self, df, zone_colors, statuses, page):
        super().__init__()
        self.df = df
        self.filtered_df = df.copy() 
        self.zone_colors = zone_colors
        self.statuses = statuses
        self.page = page

        self.search_field = ft.TextField(
            label="Buscar por nombre o dirección",
            on_change=self.on_search_change,
            can_reveal_password=True,
            expand=True
        )
        self.zone_filter_dropdown = ft.Dropdown(
            label="Filtrar por Zona",
            options=[ft.dropdown.Option("Todas")] + [ft.dropdown.Option(zone) for zone in sorted(list(self.zone_colors.keys()))],
            value="Todas",
            on_change=self.on_zone_filter_change,
            expand=True
        )
        self.status_filter_dropdown = ft.Dropdown(
            label="Filtrar por Estado",
            options=[ft.dropdown.Option("Todos")] + [ft.dropdown.Option(status) for status in self.statuses],
            value="Todos",
            on_change=self.on_status_filter_change,
            expand=True
        )

        self.data_table = ft.DataTable(
            columns=self.create_columns(),
            vertical_lines=ft.border.BorderSide(1, "black"),
            horizontal_lines=ft.border.BorderSide(1, "black"),
            column_spacing=10,
        )
        self.update_table()

        self.controls = [
            ft.Row(
                controls=[
                    self.search_field,
                    self.zone_filter_dropdown,
                    self.status_filter_dropdown,
                ],
                alignment=ft.MainAxisAlignment.START,
                spacing=10
            ),
            ft.Container(
                content=ft.ListView(
                    expand=True,
                    controls=[self.data_table]
                ),
                border=ft.border.all(1, "black"),
                border_radius=10,
                padding=10,
                height=600,
            ),
        ]
        self.spacing = 20

    def apply_filters(self):
        """Aplica los filtros de búsqueda y desplegables al DataFrame."""
        temp_df = self.df.copy()

        selected_zone = self.zone_filter_dropdown.value
        if selected_zone != "Todas":
            temp_df = temp_df[temp_df["Zona"] == selected_zone]

        selected_status = self.status_filter_dropdown.value
        if selected_status != "Todos":
            temp_df = temp_df[temp_df["Estado"] == selected_status]

        search_term = self.search_field.value.strip().upper()
        if search_term:
            temp_df = temp_df[
                temp_df.apply(lambda row: search_term in str(row['Nombre']).upper() or search_term in str(row['Dirección']).upper(), axis=1)
            ]

        self.filtered_df = temp_df
        self.update_table()
        self.page.update()

    def on_search_change(self, e):
        self.apply_filters()

    def on_zone_filter_change(self, e):
        self.apply_filters()

    def on_status_filter_change(self, e):
        self.apply_filters()

    def update_table(self):
        self.data_table.rows = self.create_rows()

    def create_columns(self):
        return [
            ft.DataColumn(ft.Text("Bulto", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Nombre", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Dirección", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Zona", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Estado", weight=ft.FontWeight.BOLD)),
        ]

    def create_rows(self):
        rows = []
        for idx, row in self.filtered_df.iterrows():
            bg_color = self.get_row_color(row)
            text_color = "black"
            cells = [
                self.create_colored_cell(row["Bult"], bg_color, text_color),
                self.create_colored_cell(row["Nombre"], bg_color, text_color),
                self.create_editable_direction_cell(row["Dirección"], bg_color, text_color, idx),
                self.create_colored_cell(row["Zona"], bg_color, text_color),
                self.create_dropdown_cell(row["Estado"], bg_color, text_color, idx),
            ]
            rows.append(ft.DataRow(cells=cells))
        return rows

    def create_colored_cell(self, text, bg_color, text_color):
        return ft.DataCell(
            ft.Container(
                content=ft.Text(text, color=text_color),
                padding=0,
                bgcolor=bg_color,
                border_radius=0,
                expand=True,
                alignment=ft.alignment.center,
            )
        )

    def create_editable_direction_cell(self, value, bg_color, text_color, idx):
        return ft.DataCell(
            ft.Container(
                content=ft.TextField(
                    value=value,
                    on_change=lambda e, i=idx: self.on_direction_change(e, i),
                    bgcolor=bg_color,
                    color=text_color,
                    border_color="transparent",
                    filled=True,
                    content_padding=5,
                    text_size=14,
                ),
                padding=5,
                bgcolor=bg_color,
                width=300,
                border_radius=0,
                expand=True,
                alignment=ft.alignment.center,
            )
        )
    
    def create_dropdown_cell(self, value, bg_color, text_color, idx):
        return ft.DataCell(
            ft.Container(
                content=ft.Dropdown(
                    value=value,
                    options=[ft.dropdown.Option(s) for s in self.statuses],
                    on_change=self.on_status_change,
                    data=idx,
                    border_color="transparent",
                    filled=True,
                    content_padding=5,
                    bgcolor=bg_color,
                    color=text_color
                ),
                padding=5,
                bgcolor=bg_color,
                border_radius=0,
                expand=True,
                alignment=ft.alignment.center,
            )
        )

    def get_row_color(self, row):
        if row["Estado"] == "Express":
            return "yellow"
        elif row["Estado"] == "Empresa":
            return "pink"
        else:
            zone = row["Zona"]
            color = self.zone_colors.get(zone, "white")
            if color.startswith("#"):
                return color
            else:
                return "white"

    def on_status_change(self, e):
        idx = e.control.data
        new_status = e.control.value
        self.df.at[idx, "Estado"] = new_status
        self.df = assign_zones_and_sort(self.df)
        self.apply_filters()
        self.page.update()

    def on_direction_change(self, e, idx):
        new_direction = e.control.value
        self.df.at[idx, "Dirección"] = new_direction
        self.df.at[idx, "Zona"] = ""
        self.df = assign_zones_and_sort(self.df)
        self.apply_filters()
        self.page.update()

class RecogidasTable(ft.Column):
    def __init__(self, page, statuses, on_update_callback):
        super().__init__()
        self.page = page
        self.statuses = statuses
        self.df = pd.DataFrame(columns=["Nombre", "Direccion", "Estado"])
        self.selected_rows = []
        self.on_update_callback = on_update_callback

        self.data_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("")),
                ft.DataColumn(ft.Text("Nombre", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("Direccion", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("Estado", weight=ft.FontWeight.BOLD)),
            ],
            rows=[]
        )
        self.add_row_button = ft.IconButton(
            icon=ft.Icons.ADD_CIRCLE,
            tooltip="Añadir fila",
            on_click=self.add_row
        )
        self.delete_row_button = ft.IconButton(
            icon=ft.Icons.DELETE,
            tooltip="Eliminar filas seleccionadas",
            on_click=self.delete_rows
        )
        self.update_table()

        self.controls = [
            ft.Row([
                self.add_row_button,
                self.delete_row_button
            ]),
            ft.Container(
                content=ft.ListView(
                    expand=True,
                    controls=[self.data_table]
                ),
                border=ft.border.all(1, "black"),
                border_radius=10,
                padding=10,
                height=600,
            ),
        ]
    
    def are_all_statuses_final(self):
        if self.df.empty:
            return False
        
        pending_statuses = ["Pendiente", "Empresa", "Express"]
        
        return all(status not in pending_statuses for status in self.df["Estado"])

    def update_table(self):
        rows = []
        for idx, row in self.df.iterrows():
            bg_color = self.get_row_color(row)
            rows.append(ft.DataRow(
                cells=[
                    self.create_checkbox_cell(idx),
                    self.create_text_field_cell(row["Nombre"], idx, "Nombre", bg_color),
                    self.create_text_field_cell(row["Direccion"], idx, "Direccion", bg_color),
                    self.create_dropdown_cell(row["Estado"], idx, "Estado", bg_color)
                ]
            ))
        self.data_table.rows = rows
        self.page.update()
    
    def on_checkbox_change(self, e, idx):
        if e.control.value:
            self.selected_rows.append(idx)
        else:
            self.selected_rows.remove(idx)

    def on_cell_change(self, e, idx, column):
        self.df.at[idx, column] = e.control.value
        self.update_table()
        self.on_update_callback()

    def on_cell_submit(self, e, idx, column):
        self.df.at[idx, column] = e.control.value
        self.on_update_callback()

    def add_row(self, e):
        new_row = pd.DataFrame([{"Nombre": "", "Direccion": "", "Estado": "Pendiente"}])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        self.update_table()
        self.on_update_callback()
    
    def delete_rows(self, e):
        if not self.selected_rows:
            return
        
        self.df = self.df.drop(self.selected_rows).reset_index(drop=True)
        self.selected_rows = []
        self.update_table()
        self.on_update_callback()

    def get_row_color(self, row):
        if row["Estado"] == "Express":
            return ft.Colors.YELLOW
        elif row["Estado"] == "Empresa":
            return ft.Colors.PINK
        return ft.Colors.WHITE

    def create_checkbox_cell(self, idx):
        return ft.DataCell(ft.Checkbox(
            value=idx in self.selected_rows,
            on_change=lambda e, i=idx: self.on_checkbox_change(e, i)
        ))

    def create_text_field_cell(self, value, idx, column, bg_color):
        return ft.DataCell(ft.Container(
            content=ft.TextField(
                value=value,
                on_submit=lambda e, i=idx: self.on_cell_submit(e, i, column),
                on_blur=lambda e, i=idx: self.on_cell_submit(e, i, column)
            ),
            bgcolor=bg_color,
            padding=5,
        ))

    def create_dropdown_cell(self, value, idx, column, bg_color):
        return ft.DataCell(ft.Container(
            content=ft.Dropdown(
                value=value,
                options=[ft.dropdown.Option(s) for s in self.statuses],
                on_change=lambda e, i=idx: self.on_cell_change(e, i, column),
                data=idx,
                border_color="transparent",
                filled=True,
                content_padding=5,
                bgcolor=bg_color,
            ),
            bgcolor=bg_color,
            padding=5
        ))

class LocalizacionesTab(ft.Column):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.df = self.load_localizaciones()
        self.filtered_df = self.df.copy()
        self.selected_rows = []
        
        self.file_picker = ft.FilePicker(on_result=self.on_file_picker_result)
        self.page.overlay.append(self.file_picker)

        self.search_field = ft.TextField(
            label="Buscar por nombre o descripción",
            on_change=self.on_search_change,
            can_reveal_password=True,
        )

        self.dialog_nombre = ft.TextField(label="Nombre")
        self.dialog_descripcion = ft.TextField(label="Descripción", multiline=True)
        self.dialog_coordenadas = ft.TextField(label="Coordenadas (latitud,longitud)")
        self.dialog_imagen_path = ft.Text("Ninguna imagen seleccionada.")
        self.dialog_imagen_file_name = None
        self.dialog_edit_idx = None
        
        self.edit_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Añadir/Editar Localización"),
            content=ft.Column([
                self.dialog_nombre,
                self.dialog_descripcion,
                self.dialog_coordenadas,
                ft.Row([
                    ft.Text("Imagen:", weight=ft.FontWeight.BOLD),
                    ft.ElevatedButton("Seleccionar Imagen", on_click=self.open_file_picker),
                    self.dialog_imagen_path
                ]),
            ], tight=True),
            actions=[
                ft.TextButton("Cancelar", on_click=self.close_edit_dialog),
                ft.TextButton("Guardar", on_click=self.save_location)
            ]
        )
        self.page.overlay.append(self.edit_dialog)

        self.add_button = ft.ElevatedButton(
            text="Añadir Localización",
            icon=ft.Icons.ADD_LOCATION_ALT_OUTLINED,
            on_click=self.open_add_dialog
        )
        self.delete_button = ft.ElevatedButton(
            text="Eliminar Seleccionadas",
            icon=ft.Icons.DELETE,
            on_click=self.delete_selected_rows,
            bgcolor=ft.Colors.RED,
            color=ft.Colors.WHITE
        )

        self.data_table = ft.DataTable(
            columns=self.create_columns(),
            rows=self.create_rows(),
            vertical_lines=ft.border.BorderSide(1, "black"),
            horizontal_lines=ft.border.BorderSide(1, "black"),
            column_spacing=10
        )
        
        self.controls = [
            ft.Row(
                [self.add_button, self.delete_button],
                alignment=ft.MainAxisAlignment.END
            ),
            self.search_field,
            ft.Container(
                content=ft.ListView(
                    expand=True,
                    controls=[self.data_table]
                ),
                border=ft.border.all(1, "black"),
                border_radius=10,
                padding=10,
                height=600,
            ),
        ]
        self.spacing = 20

    def load_localizaciones(self):
        if LOCALIZACIONES_FILE.exists():
            with open(LOCALIZACIONES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return pd.DataFrame(data)
        return pd.DataFrame(columns=["nombre", "descripcion", "coordenadas", "imagen"])
    
    def save_localizaciones(self):
        with open(LOCALIZACIONES_FILE, "w", encoding="utf-8") as f:
            json.dump(self.df.to_dict("records"), f, indent=4)

    def on_search_change(self, e):
        search_term = e.control.value.upper()
        if search_term:
            self.filtered_df = self.df[
                self.df.apply(lambda row: search_term in (row['nombre'] + row['descripcion']).upper(), axis=1)
            ]
        else:
            self.filtered_df = self.df.copy()
        self.update_table()

    def update_table(self):
        self.data_table.rows = self.create_rows()
        self.page.update()
        
    def create_columns(self):
        return [
            ft.DataColumn(ft.Text("")),
            ft.DataColumn(ft.Text("Nombre", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Descripción", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Coordenadas", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Acciones", weight=ft.FontWeight.BOLD)),
        ]

    def create_rows(self):
        rows = []
        for idx, row in self.filtered_df.iterrows():
            rows.append(ft.DataRow(
                cells=[
                    ft.DataCell(ft.Checkbox(
                        value=idx in self.selected_rows,
                        on_change=lambda e, i=idx: self.on_checkbox_change(e, i)
                    )),
                    ft.DataCell(ft.Text(row["nombre"])),
                    ft.DataCell(ft.Text(row["descripcion"])),
                    ft.DataCell(ft.Text(row["coordenadas"])),
                    ft.DataCell(ft.Row([
                        ft.IconButton(
                            icon=ft.Icons.MAP_OUTLINED,
                            tooltip="Navegar en Google Maps",
                            on_click=lambda e, coords=row["coordenadas"]: self.open_Maps(coords)
                        ),
                        ft.IconButton(
                            icon=ft.Icons.EDIT,
                            tooltip="Editar localización",
                            on_click=lambda e, i=idx: self.open_edit_dialog(i)
                        ),
                    ])),
                ]
            ))
        return rows
    
    def on_checkbox_change(self, e, idx):
        if e.control.value:
            self.selected_rows.append(idx)
        else:
            self.selected_rows.remove(idx)
            
    def open_add_dialog(self, e):
        self.dialog_nombre.value = ""
        self.dialog_descripcion.value = ""
        self.dialog_coordenadas.value = ""
        self.dialog_imagen_path.value = "Ninguna imagen seleccionada."
        self.dialog_imagen_file_name = None
        self.dialog_edit_idx = None
        self.edit_dialog.open = True
        self.page.update()

    def open_edit_dialog(self, idx):
        location = self.df.loc[idx]
        self.dialog_nombre.value = location["nombre"]
        self.dialog_descripcion.value = location["descripcion"]
        self.dialog_coordenadas.value = location["coordenadas"]
        self.dialog_imagen_file_name = location["imagen"]
        self.dialog_imagen_path.value = location["imagen"] if location["imagen"] else "Ninguna imagen seleccionada."
        self.dialog_edit_idx = idx
        self.edit_dialog.open = True
        self.page.update()

    def close_edit_dialog(self, e):
        self.edit_dialog.open = False
        self.page.update()
        
    def save_location(self, e):
        new_location = {
            "nombre": self.dialog_nombre.value,
            "descripcion": self.dialog_descripcion.value,
            "coordenadas": self.dialog_coordenadas.value,
            "imagen": self.dialog_imagen_file_name or ""
        }
        
        if self.dialog_edit_idx is not None:
            self.df.loc[self.dialog_edit_idx] = new_location
        else:
            new_row_df = pd.DataFrame([new_location])
            self.df = pd.concat([self.df, new_row_df], ignore_index=True)
            
        self.save_localizaciones()
        self.filtered_df = self.df.copy()
        self.update_table()
        self.close_edit_dialog(e)
        self.page.snack_bar.content = ft.Text("✅ Localización guardada correctamente.")
        self.page.snack_bar.open = True
        self.page.update()

    def delete_selected_rows(self, e):
        if self.selected_rows:
            self.df = self.df.drop(self.selected_rows).reset_index(drop=True)
            self.save_localizaciones()
            self.selected_rows.clear()
            self.filtered_df = self.df.copy()
            self.update_table()
            self.page.snack_bar.content = ft.Text("🗑️ Localizaciones eliminadas.")
            self.page.snack_bar.open = True
            self.page.update()

    def open_file_picker(self, e):
        self.file_picker.pick_files(
            allowed_extensions=["jpg", "jpeg", "png"],
            allow_multiple=False
        )

    def on_file_picker_result(self, e):
        if e.files and e.files[0].path:
            original_path = Path(e.files[0].path)
            file_name = original_path.name
            destination_path = IMAGENES_DIR / file_name
            shutil.copy(original_path, destination_path)
            self.dialog_imagen_path.value = file_name
            self.dialog_imagen_file_name = file_name
            self.page.update()

    def open_Maps(self, coords):
        if coords:
            formatted_coords = quote(coords.strip())
            # URL corregida con un zoom más amplio (45y) para una mejor visualización.
            url = f"https://www.google.com/maps/@{formatted_coords},3a,45y,347.76h,83.03t/data=!3m7!1e1!3m5!1sJ05rbiEwK-DXSdp_jxzo0g!2e0!6shttps:%253A%252F%252Fstreetviewpixels-pa.googleapis.com%252Fv1%252Fthumbnail%253Fcb_client%253Dmaps_sv.tactile%2526w%253D900%2526h%253D600%2526pitch%253D6.970100062932445%2526panoid%253DJ05rbiEwK-DXSdp_jxzo0g%2526yaw%253D347.75987781236455!7i16384!8i8192?hl=es&entry=ttu"
            self.page.launch_url(url)