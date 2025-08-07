import flet as ft
import os
from dotenv import load_dotenv

class LoginPage(ft.View):
    def __init__(self, page: ft.Page, on_login_success):
        super().__init__()
        self.page = page
        self.on_login_success = on_login_success
        self.route = "/"
        self.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.horizontal_alignment = ft.CrossAxisAlignment.CENTER

        self.username_field = ft.TextField(
            label="Usuario",
            width=300,
            on_submit=self.handle_login
        )
        self.password_field = ft.TextField(
            label="Contraseña",
            password=True,
            can_reveal_password=True,
            width=300,
            on_submit=self.handle_login
        )
        self.login_button = ft.ElevatedButton(
            text="Iniciar Sesión",
            on_click=self.handle_login,
            width=300,
        )
        self.error_text = ft.Text(
            value="",
            color=ft.Colors.RED,
            visible=False
        )

        self.controls = [
            ft.Text("Iniciar Sesión", size=30, weight=ft.FontWeight.BOLD),
            self.username_field,
            self.password_field,
            self.login_button,
            self.error_text
        ]
        
    def handle_login(self, e):
        load_dotenv()
        
        username = self.username_field.value
        password = self.password_field.value
        
        # Obtenemos las credenciales del archivo .env
        env_username = os.getenv("LOGIN_USER")
        env_password = os.getenv("LOGIN_PASS")

        print(f"DEBUG: Intento de login con usuario: {username}")
        
        if username == env_username and password == env_password:
            print("DEBUG: Login exitoso. Guardando sesión.")
            self.page.client_storage.set("user_authenticated", "true")
            self.error_text.visible = False
            self.page.update()
            self.on_login_success()
        else:
            print("DEBUG: Login fallido. Usuario o contraseña incorrectos.")
            self.error_text.value = "Usuario o contraseña incorrectos."
            self.error_text.visible = True
            self.page.update()