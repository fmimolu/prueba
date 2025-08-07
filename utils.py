import pandas as pd
import pdfplumber
import json
import re
import unidecode
from rapidfuzz import fuzz, process
from pathlib import Path

# Configuración de direcciones
DIRECTIONS_PATH = Path("direcciones.json")

def extract_directions_info(json_path):
    with open(json_path, "r", encoding="utf-8") as file:
        directions_dict = json.load(file)

    dir_zone_order = []
    zone_colors = {}
    all_statuses = set()
    
    for zone, info in directions_dict.items():
        zone_colors[zone] = info["color"]
        all_statuses.update(info["estados"])
        for order, direction in enumerate(info["direcciones"]):
            dir_zone_order.append((direction.upper(), zone, order))

    direction_texts = [direction for (direction, zone, order) in dir_zone_order]
    return dir_zone_order, direction_texts, zone_colors, sorted(list(all_statuses))

# Inicialización de las variables globales
DIR_INFO, DIR_TEXTS, ZONE_COLORS, STATUSES = extract_directions_info(DIRECTIONS_PATH)

def normalize(text):
    text = unidecode.unidecode(text).upper()
    patterns_to_remove = [
        r"\b(CALLE|C/ DE|CL|CARRER|CARRER DE|AVINGUDA|AVINGUDA DE|AVENIDA|AVENIDA DE|CL|PASEO|PASSEIG|PLAZA|PLZ|PARTIDA|CAMINO|CM|VI|PDA|PARTIDA)\b",
        r"\b(BAJO|BAJOS|PLANTA|ENTLO|PUERTA|PISO|PRIMERO|SEGUNDO|TERCERO|ATCO|ATICO|ATIKO)\b",
        r"\b(NUMERO|NUM|Nº|NO|N|PASEO)\b",
        r"\b(ESQUINA|VERTICAL|ESQ|URBANIZACION|ADOSADO)\b",
        r"\b(CASA|PISO|PUERTA|PLANTA|URB|IZQ|ESC|ESCALERA|EDF|EDIFICIO)\b",
        r"\b(AVENIDA|AV|AVD|AVDA|AVINGUDA|BENICARLO|PORTAL)\b",
    ]

    for pattern in patterns_to_remove:
        text = re.sub(pattern, "", text)

    text = re.sub(r"\b\d+\b", "", text)
    text = re.sub(r"\b\d+[A-Z]\b", "", text)
    text = re.sub(r"\b[A-Z]\d+\b", "", text)
    text = re.sub(r"\b\d+[ºª]?\s?[A-Z]\b", "", text)
    text = re.sub(r"\b[A-Z]\s?\d+[ºª]?\b", "", text)
    text = re.sub(r"\b[A-Z]\b", "", text)
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()

def build_dataframe_from_pdf(pdf_path):
    column_edges = [71.94, 122.58, 188.47, 234.01, 261.80, 285.01,
                    325.49, 361.03, 392.61, 413.06, 439.73,
                    524.49, 698.98, 790.04, 804.23]

    all_tables = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(use_text_flow=True)
            rows = {}
            for word in words:
                top = round(word["top"] / 5) * 5
                if top not in rows:
                    rows[top] = []
                rows[top].append(word)
            sorted_rows = [rows[t] for t in sorted(rows)]
            table_data = []
            for row in sorted_rows:
                row_cells = [""] * (len(column_edges) + 1)
                for word in row:
                    x_center = (word["x0"] + word["x1"]) / 2
                    for i, edge in enumerate(column_edges):
                        if x_center < edge:
                            row_cells[i] += word["text"] + " "
                            break
                    else:
                        row_cells[-1] += word["text"] + " "
                table_data.append([cell.strip() for cell in row_cells])
            df = pd.DataFrame(table_data)
            all_tables.append(df)
    combined_df = pd.concat([t for t in all_tables], ignore_index=True)
    header_index = 1
    for i, row in combined_df.iterrows():
        if all(keyword in row.astype(str).values for keyword in ["Bult", "Nombre", "Dirección"]):
            header_index = i
            break
    combined_df.columns = combined_df.iloc[header_index].values
    combined_df = combined_df.iloc[header_index + 1:].reset_index(drop=True)
    clean_df = combined_df[
        combined_df["Bult"].notna() & (combined_df["Bult"].str.strip() != "") &
        combined_df["Nombre"].notna() & (combined_df["Nombre"].str.strip() != "") &
        combined_df["Dirección"].notna() & (combined_df["Dirección"].str.strip() != "")
    ]
    filtered_df = clean_df[["Bult", "Nombre", "Dirección"]].dropna()
    filtered_df = filtered_df.map(lambda x: x.upper() if isinstance(x, str) else x)
    filtered_df["Zona"] = ""
    filtered_df["Estado"] = "Pendiente"
    filtered_df.loc[filtered_df["Nombre"] == "PARCELSHOP.:PS", "Estado"] = "Entregado"
    return filtered_df

def assign_zone(direction):
    direction_normalized = normalize(direction)
    for idx, json_text in enumerate(DIR_TEXTS):
        json_text_normalized = normalize(json_text)
        if json_text_normalized in direction_normalized:
            return pd.Series({
                "Zona": DIR_INFO[idx][1],
                "JSON": json_text,
                "Orden": DIR_INFO[idx][2]
            })
    return pd.Series({"Zona": "", "JSON": "", "Orden": ""})

def assign_zones_and_sort(df):
    final_states = ["Entregado", "Ausente", "Cerrado", "No Acepta"]
    mask = ~df["Estado"].isin(final_states)
    df.loc[mask, ["Zona", "JSON", "Orden"]] = df.loc[mask, "Dirección"].apply(assign_zone)
    status_order = {
        "Express": 0,
        "Empresa": 1,
        "Pendiente": 2,
        "Ausente": 3,
        "No Acepta": 4,
        "Cerrado": 5,
        "Entregado": 6
    }
    df["_sort_status_key"] = df["Estado"].map(status_order).fillna(len(status_order))
    df = df.sort_values(
        by=["_sort_status_key", "Zona", "Orden"],
        ascending=[True, True, True],
        kind="stable"
    ).drop(columns=["_sort_status_key"]).reset_index(drop=True)
    return df