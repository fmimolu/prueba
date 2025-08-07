import os
from dotenv import load_dotenv

load_dotenv()

def check_credentials(username, password):
    """
    Verifica si las credenciales proporcionadas coinciden con las del archivo .env.
    """
    env_user = os.getenv("LOGIN_USER")
    env_pass = os.getenv("LOGIN_PASS")
    
    if not all([env_user, env_pass]):
        print("Error: No se encontraron las credenciales en el archivo .env")
        return False
        
    return username == env_user and password == env_pass