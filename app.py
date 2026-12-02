# Evaluación · Tablero publicado con tu propia API
# Dashboard TMDB (The Movie Database)
# Herramientas de Visualización · Unidad III · UPQ
#
#     pip install -r requirements.txt
#     streamlit run app.py
#
# El token NO va en el código ni en el repositorio.
#   · En tu equipo:       .streamlit/secrets.toml  →  tmdb_token = "eyJ..."
#   · En Streamlit Cloud: Settings → Secrets       →  la misma línea
#   (Para pruebas locales también se acepta token.txt, que está en .gitignore)
#
# Este producto usa la API de TMDB, pero no está avalado ni certificado por TMDB.

import os
import time
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ─── Paleta del curso ───────────────────────────────────────────────────
GRIS = "#B9C3D1"      # contexto
AZUL = "#1C4C9A"      # lo que se destaca
NARANJA = "#E69F00"   # segundo acento: casos extremos
TEXTO = "#333333"
FUENTE = "Fuente: TMDB (themoviedb.org)"

# ─── Configuración de la API ────────────────────────────────────────────
BASE = "https://api.themoviedb.org/3"
ENDPOINT = f"{BASE}/discover/movie"
PARAMETROS = {
    "primary_release_date.gte": "2015-01-01",
    "primary_release_date.lte": "2024-12-31",
    "sort_by": "vote_count.desc",
    "include_adult": "false",
    "language": "es-MX",
}
PAGINAS = 20                                   # 20 × 20 = 400 películas
POSTER = "https://image.tmdb.org/t/p/w185"
CARPETA = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_TOKEN = os.path.join(CARPETA, "token.txt")
MARCADOR = "AQUI_VA_TU_TOKEN"

st.set_page_config(page_title="Dashboard TMDB", page_icon="🎬", layout="wide")


class ErrorTMDB(Exception):
    """Error con un mensaje listo para mostrarse en el dashboard."""


# ═══════════════════════════════════════════════════════════════════════
# 1 · TOKEN: vive fuera del código y se valida
# ═══════════════════════════════════════════════════════════════════════
def leer_token():
    """Busca el token en st.secrets (local y Cloud), luego en la variable
    de entorno TMDB_TOKEN y al final en token.txt (solo en tu equipo)."""
    token, origen = "", ""
    try:
        token = str(st.secrets.get("tmdb_token", "")).strip()
        origen = "st.secrets"
    except Exception:                           # no existe secrets.toml
        token = ""
    if not token:
        token = os.environ.get("TMDB_TOKEN", "").strip()
        origen = "variable de entorno TMDB_TOKEN"
    if not token and os.path.exists(ARCHIVO_TOKEN):
        with open(ARCHIVO_TOKEN, encoding="utf-8") as f:
            token = f.read().strip().strip('"').strip("'")
        origen = "token.txt"

    if not token or token == MARCADOR:
        raise ErrorTMDB(
            "Falta el token de TMDB. En tu equipo ponlo en "
            "`.streamlit/secrets.toml` y en Streamlit Cloud en "
            "Settings → Secrets, con la línea: `tmdb_token = \"tu-token\"`.")

    # Token de lectura (JWT, empieza con eyJ) o API key v3 (32 caracteres)
    es_jwt = token.startswith("eyJ") and token.count(".") == 2 and len(token) > 100
    es_key = len(token) == 32 and token.isalnum()
    if not (es_jwt or es_key):
        raise ErrorTMDB(
            f"El token en {origen} no tiene el formato esperado "
            f"({len(token)} caracteres). Usa el «Token de acceso de lectura» "
            "(empieza con eyJ) o la «Clave de la API» (32 caracteres).")
    return token, origen


# ═══════════════════════════════════════════════════════════════════════
# 2 · PETICIONES: revisar estado y tipo de contenido
# ═══════════════════════════════════════════════════════════════════════
def pedir(url, params, token):
    if token.startswith("eyJ"):
        encabezados, extra = {"Authorization": f"Bearer {token}"}, {}
    else:
        encabezados, extra = {}, {"api_key": token}
    try:
        respuesta = requests.get(
            url, params={**params, **extra}, timeout=30,
            headers={**encabezados, "Accept": "application/json",
                     "User-Agent": "UPQ-HerramientasVisualizacion/1.0"})
    except requests.RequestException as e:
        raise ErrorTMDB(f"No se pudo conectar con TMDB ({e.__class__.__name__}). "
                        "Revisa tu conexión e inténtalo de nuevo.")

    estado = respuesta.status_code
    mensajes = {
        401: "401: TMDB rechazó el token. Revisa que esté completo y vigente.",
        400: "400: la petición está mal armada (revisa los parámetros).",
        404: "404: ese recurso no existe; revisa la URL del endpoint.",
        429: "429: demasiadas peticiones seguidas. Espera unos segundos.",
    }
    if estado in mensajes:
        raise ErrorTMDB(mensajes[estado])
    if estado >= 400:
        raise ErrorTMDB(f"TMDB respondió con estado {estado}.")
    # Un 200 no garantiza JSON: puede llegar una página de error en HTML
    if "json" not in (respuesta.headers.get("Content-Type") or ""):
        raise ErrorTMDB("La respuesta de TMDB no es JSON.")
    return respuesta.json()


# ═══════════════════════════════════════════════════════════════════════
# 3 · DESCARGA CON CACHÉ: mover un control NO dispara otra petición
# ═══════════════════════════════════════════════════════════════════════
@st.cache_data(ttl=12 * 60 * 60, show_spinner="Consultando TMDB (20 páginas)…")
def descargar(token, paginas=PAGINAS):
    generos = pedir(f"{BASE}/genre/movie/list", {"language": "es-MX"},
                    token).get("genres", [])
    peliculas, total = [], None
    for pagina in range(1, paginas + 1):
        datos = pedir(ENDPOINT, {**PARAMETROS, "page": pagina}, token)
        total = datos.get("total_results", total)
        peliculas.extend(datos.get("results", []))
        if pagina >= datos.get("total_pages", paginas):
            break
        time.sleep(0.2)                         # no saturar el servidor
    return {
        "endpoint": ENDPOINT,
        "paginas": paginas,
        "descargado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_results": total,
        "genres": generos,
        "results": peliculas,
    }


@st.cache_data(ttl=60 * 60, show_spinner=False)
def buscar_pelicula(texto, token):
    """Búsqueda en vivo (endpoint /search/movie), también con caché."""
    datos = pedir(f"{BASE}/search/movie",
                  {"query": texto, "language": "es-MX",
                   "include_adult": "false", "page": 1}, token)
    return datos.get("results", [])


# ═══════════════════════════════════════════════════════════════════════
# 4 · LIMPIEZA documentada en una bitácora
# ═══════════════════════════════════════════════════════════════════════
@st.cache_data(show_spinner=False)
def limpiar(datos):
    """Devuelve (df limpio, bitácora de limpieza como lista de textos)."""
    nombre_genero = {g["id"]: g["name"] for g in datos["genres"]}
    filas = []
    for p in datos["results"]:
        ids = p.get("genre_ids") or []
        filas.append({
            "id": p.get("id"),
            "titulo": p.get("title"),
            "titulo_original": p.get("original_title"),
            "estreno": p.get("release_date"),
            "calificacion": p.get("vote_average"),
            "votos": p.get("vote_count"),
            "popularidad": p.get("popularity"),
            "idioma": p.get("original_language"),
            "genero": nombre_genero.get(ids[0]) if ids else None,
            "generos": ", ".join(nombre_genero.get(i, str(i)) for i in ids),
            "poster": p.get("poster_path"),
            "sinopsis": p.get("overview"),
        })
    df = pd.DataFrame(filas)
    log = []
    if df.empty:
        return df, ["La API no devolvió películas."]
    log.append(f"Registros al cargar: {len(df)}")
    faltantes = df[["titulo", "estreno", "calificacion", "votos",
                    "popularidad", "genero"]].isna().sum()
    log.append("Faltantes al cargar: " + (
        ", ".join(f"{c}={v}" for c, v in faltantes.items() if v) or "ninguno"))

    dup = int(df.duplicated(subset="id").sum())
    df = df.drop_duplicates(subset="id")
    log.append(f"Duplicados eliminados (mismo id): {dup}")

    antes = df["estreno"].notna().sum()
    df["estreno"] = pd.to_datetime(df["estreno"], format="%Y-%m-%d",
                                   errors="coerce")
    log.append("estreno: texto → fecha; perdidos al convertir: "
               f"{antes - df['estreno'].notna().sum()}")

    for col in ["calificacion", "votos", "popularidad"]:
        antes = df[col].notna().sum()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        log.append(f"{col}: a número; perdidos al convertir: "
                   f"{antes - df[col].notna().sum()}")

    sin_votos = int((df["votos"] == 0).sum())
    df.loc[df["votos"] == 0, "calificacion"] = np.nan
    log.append(f"Calificación con 0 votos tratada como faltante: {sin_votos}")

    df = df.dropna(subset=["estreno", "genero", "calificacion", "votos"]
                   ).reset_index(drop=True)
    if df.empty:
        return df, log + ["No quedó ningún registro utilizable."]
    df["anio"] = df["estreno"].dt.year.astype(int)

    principales = df["genero"].value_counts().head(7).index
    df["genero_grupo"] = df["genero"].where(df["genero"].isin(principales),
                                            "Otros")
    log.append(f"Registros utilizables (con fecha, género y calificación): "
               f"{len(df)}")
    log.append(f"Géneros: 7 principales + «Otros» "
               f"({df['genero_grupo'].nunique()} grupos)")
    return df, log


def estilo(fig, titulo, x, y, alto=430):
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=16)),
        xaxis_title=x, yaxis_title=y, height=alto, template="plotly_white",
        margin=dict(l=10, r=10, t=60, b=100), showlegend=False,
        annotations=list(fig.layout.annotations) + [dict(
            text=FUENTE, xref="paper", yref="paper", x=1, y=0,
            yanchor="top", yshift=-70,      # en píxeles: debajo del eje X
            showarrow=False, font=dict(size=10, color="#888888"),
            xanchor="right")])
    return fig


# ═══════════════════════════════════════════════════════════════════════
# CARGA (con manejo de errores: nunca pantalla roja)
# ═══════════════════════════════════════════════════════════════════════
st.sidebar.title("🎬 TMDB")
st.sidebar.caption("Las 400 películas más votadas estrenadas de 2015 a 2024")

try:
    TOKEN, ORIGEN = leer_token()
    datos = descargar(TOKEN)
except ErrorTMDB as e:
    st.title("¿Cómo califica el público a las películas más vistas?")
    st.error(str(e))
    st.stop()
except Exception as e:                          # cualquier imprevisto
    st.title("¿Cómo califica el público a las películas más vistas?")
    st.error(f"No se pudieron obtener los datos de TMDB "
             f"({e.__class__.__name__}). Inténtalo más tarde.")
    st.stop()

df_total, bitacora = limpiar(datos)
if df_total.empty:
    st.error("TMDB respondió, pero no llegaron películas utilizables.")
    st.stop()

with st.sidebar.expander("Fuente de datos"):
    st.write(f"Datos consultados en vivo a la API el **{datos['descargado']}** "
             "y guardados en caché 12 horas.")
    st.caption(f"Token leído desde {ORIGEN} ✔")
    if st.button("（￣︶￣）↗  Volver a consultar la API"):
        st.cache_data.clear()
        st.rerun()

# ─── Filtros ────────────────────────────────────────────────────────────
st.sidebar.subheader("Filtros")
a_min, a_max = int(df_total["anio"].min()), int(df_total["anio"].max())
anios = st.sidebar.slider("Año de estreno", a_min, a_max, (a_min, a_max))
grupos = sorted(df_total["genero_grupo"].unique())
sel_generos = st.sidebar.multiselect("Género principal", grupos, default=grupos)
v_min, v_max = int(df_total["votos"].min()), int(df_total["votos"].max())
min_votos = st.sidebar.number_input("Mínimo de votos", v_min, v_max, v_min,
                                    step=500)
idiomas = df_total["idioma"].value_counts()
sel_idioma = st.sidebar.selectbox(
    "Idioma original", ["Todos"] + [f"{i} ({n})" for i, n in idiomas.items()])

df = df_total[df_total["anio"].between(*anios)
              & df_total["genero_grupo"].isin(sel_generos)
              & (df_total["votos"] >= min_votos)]
if sel_idioma != "Todos":
    df = df[df["idioma"] == sel_idioma.split(" ")[0]]

st.sidebar.caption("Este producto usa la API de TMDB, pero no está avalado "
                   "ni certificado por TMDB.")

# ─── Encabezado y KPIs ──────────────────────────────────────────────────
st.title("¿Cómo califica el público a las películas más vistas?")
total_tmdb = datos.get("total_results") or 0
st.caption(f"{len(df)} de {len(df_total)} películas con los filtros actuales · "
           f"TMDB reporta {total_tmdb:,} películas en 2015–2024")

if len(df) < 5:
    st.warning("Con estos filtros quedan menos de 5 películas. Amplía el "
               "rango de años, agrega géneros, baja el mínimo de votos o "
               "elige «Todos» en idioma.")
    st.stop()

cal = df["calificacion"]
mediana = cal.median()
rel = df[df["votos"] > 0].copy()
rel["log_votos"] = np.log10(rel["votos"])
r = (rel["log_votos"].corr(rel["calificacion"])
     if len(rel) > 2 and rel["log_votos"].nunique() > 1 else np.nan)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Películas", f"{len(df)}")
k2.metric("Calificación mediana", f"{mediana:.2f}",
          f"{mediana - df_total['calificacion'].median():+.2f} vs. total"
          if len(df) != len(df_total) else None)
k3.metric("Bajo 6", f"{(cal < 6).mean() * 100:.1f} %")
k4.metric("8 o más", f"{(cal >= 8).mean() * 100:.1f} %")
k5.metric("r (votos vs. calificación)", "—" if np.isnan(r) else f"{r:.2f}")

t1, t2, t3, t4, t5, t6 = st.tabs([
    "📊 Distribución", "📦 Comparación", "🔗 Relación", "📈 Evolución",
    "🗂️ Explorar datos", "🔎 Buscar en TMDB"])

# ─── 1. DISTRIBUCIÓN ───────────────────────────────────────────────────
with t1:
    fig = go.Figure(go.Histogram(
        x=cal, xbins=dict(start=np.floor(cal.min() * 4) / 4, end=10, size=0.25),
        marker=dict(color=GRIS, line=dict(color="white", width=1)),
        hovertemplate="%{x}: %{y} películas<extra></extra>"))
    fig.add_vline(x=mediana, line=dict(color=AZUL, width=3),
                  annotation_text=f"<b>Mediana: {mediana:.1f}</b>",
                  annotation_font_color=AZUL)
    bajas, altas = (cal < 6).mean() * 100, (cal >= 8).mean() * 100
    estilo(fig, f"La mitad tiene {mediana:.1f} o más; "
           f"{bajas:.0f} % baja de 6 y {altas:.0f} % llega a 8",
           "Calificación promedio de los usuarios de TMDB (puntos, 0 a 10)",
           "Número de películas")
    st.plotly_chart(fig)

    c1, c2 = st.columns(2)
    q1, q3 = cal.quantile([0.25, 0.75])
    c1.markdown(f"**Mitad central:** de {q1:.1f} a {q3:.1f}. Entre las "
                "películas que mucha gente vio el público casi no reprueba: "
                "un 6.5 ya es una calificación baja en este grupo.")
    extremos = pd.concat([df.nsmallest(3, "calificacion"),
                          df.nlargest(3, "calificacion")])
    c2.dataframe(extremos[["titulo", "anio", "calificacion", "votos"]]
                 .rename(columns=str.capitalize), hide_index=True)

# ─── 2. COMPARACIÓN ────────────────────────────────────────────────────
with t2:
    conteo = df["genero_grupo"].value_counts()
    validos = conteo[conteo >= 10].index                # mínimo 10 por grupo
    comp = df[df["genero_grupo"].isin(validos)]
    if comp["genero_grupo"].nunique() < 2:
        st.info("Para comparar se necesitan al menos 2 géneros con 10 "
                "películas o más. Amplía los filtros.")
    else:
        orden = comp.groupby("genero_grupo")["calificacion"].median() \
                    .sort_values()
        mejor, peor = orden.index[-1], orden.index[0]
        fig = go.Figure()
        for g in orden.index:
            sub = comp[comp["genero_grupo"] == g]
            color = AZUL if g == mejor else GRIS
            fig.add_trace(go.Box(
                x=sub["calificacion"], name=f"{g} (n={conteo[g]})",
                marker_color=color, fillcolor=color,
                line=dict(color=TEXTO, width=1), boxpoints="outliers",
                text=sub["titulo"], orientation="h",
                hovertemplate="%{text}: %{x}<extra></extra>"))
        estilo(fig, f"{mejor} es el género mejor calificado (mediana "
               f"{orden[mejor]:.1f}); {peor}, el más bajo ({orden[peor]:.1f})",
               "Calificación promedio (puntos, 0 a 10)",
               "Género principal (número de películas)", alto=480)
        st.plotly_chart(fig)

        resumen = comp.groupby("genero_grupo").agg(
            peliculas=("id", "size"), mediana=("calificacion", "median"),
            rango_intercuartil=("calificacion",
                                lambda s: s.quantile(.75) - s.quantile(.25)),
            votos_medianos=("votos", "median")
        ).sort_values("mediana", ascending=False).round(2)
        st.dataframe(resumen)
        st.caption("Rango intercuartil = ancho de la caja: entre más grande, "
                   "más irregular es el género. Los grupos con menos de 10 "
                   "películas no se comparan.")

# ─── 3. RELACIÓN ───────────────────────────────────────────────────────
with t3:
    if len(rel) < 5 or rel["log_votos"].nunique() < 2:
        st.info("Se necesitan más películas para estimar la relación.")
    else:
        pend, inter = np.polyfit(rel["log_votos"], rel["calificacion"], 1)
        rel["diferencia"] = rel["calificacion"] - (pend * rel["log_votos"]
                                                   + inter)
        n_fuera = st.slider("Películas a resaltar (las más alejadas de la "
                            "tendencia)", 0, 10, 4)
        fuera = rel.loc[rel["diferencia"].abs().nlargest(n_fuera).index]

        if abs(r) < 0.2:
            lectura = "Tener más votos casi no dice nada de la calificación"
        elif r > 0:
            lectura = ("Las más votadas tienden a estar mejor calificadas"
                       if r >= 0.4 else
                       "Más votos van con calificación un poco más alta")
        else:
            lectura = "Las más votadas tienden a calificarse más bajo"

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=rel["votos"], y=rel["calificacion"], mode="markers",
            marker=dict(color=GRIS, size=8, opacity=0.85),
            customdata=np.stack([rel["titulo"], rel["anio"],
                                 rel["genero"]], axis=-1),
            hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>"
                          "%{customdata[2]}<br>%{x:,} votos · %{y}"
                          "<extra></extra>"))
        xs = np.linspace(rel["log_votos"].min(), rel["log_votos"].max(), 50)
        fig.add_trace(go.Scatter(x=10 ** xs, y=pend * xs + inter, mode="lines",
                                 line=dict(color=AZUL, width=3),
                                 hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=fuera["votos"], y=fuera["calificacion"], mode="markers+text",
            marker=dict(color=NARANJA, size=11), text=fuera["titulo"],
            textposition="top right", textfont=dict(color=TEXTO, size=11),
            hovertemplate="<b>%{text}</b><br>%{x:,} votos · %{y}"
                          "<extra></extra>"))
        fig.update_xaxes(type="log")
        estilo(fig, f"{lectura} (r = {r:.2f}); en naranja, las más alejadas "
               "de la tendencia",
               "Número de votos (películas, escala logarítmica)",
               "Calificación promedio (puntos, 0 a 10)", alto=520)
        st.plotly_chart(fig)
        st.markdown(f"Cada vez que los votos se multiplican por 10, la "
                    f"calificación cambia en promedio **{pend:+.2f} puntos**. "
                    "La dispersión es grande: la fama atrae votos, no "
                    "necesariamente buena calificación.")

# ─── 4. EVOLUCIÓN ──────────────────────────────────────────────────────
with t4:
    por_anio = df.groupby("anio")["calificacion"].agg(
        mediana="median", p25=lambda s: s.quantile(0.25),
        p75=lambda s: s.quantile(0.75), n="size")
    por_anio = por_anio[por_anio["n"] >= 5]             # años con pocas fuera
    if len(por_anio) < 2:
        st.info("Se necesitan al menos 2 años con 5 películas o más. "
                "Amplía el rango de años.")
    else:
        k = min(3, len(por_anio) // 2)
        ini, fin = por_anio.index[:k], por_anio.index[-k:]
        m0 = df[df["anio"].isin(ini)]["calificacion"].median()
        m1 = df[df["anio"].isin(fin)]["calificacion"].median()
        rango = lambda a: f"{a[0]}–{a[-1]}" if len(a) > 1 else f"{a[0]}"
        if abs(m1 - m0) < 0.15:
            titulo4 = (f"La calificación típica casi no cambió: {m0:.1f} en "
                       f"{rango(ini)} contra {m1:.1f} en {rango(fin)}")
        else:
            titulo4 = (f"La calificación típica {'bajó' if m1 < m0 else 'subió'}"
                       f" de {m0:.1f} ({rango(ini)}) a {m1:.1f} ({rango(fin)})")

        x = list(por_anio.index)
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=x + x[::-1], y=list(por_anio["p75"]) + list(por_anio["p25"])[::-1],
            fill="toself", fillcolor="rgba(185,195,209,0.55)",
            line=dict(width=0), hoverinfo="skip", name="Mitad central"))
        fig.add_trace(go.Scatter(
            x=x, y=por_anio["mediana"], mode="lines+markers",
            line=dict(color=AZUL, width=3), marker=dict(size=9),
            customdata=por_anio["n"],
            hovertemplate="%{x}: mediana %{y:.2f} (%{customdata} películas)"
                          "<extra></extra>"))
        fig.add_annotation(x=x[0], y=por_anio["p75"].iloc[0], xanchor="left",
                           yanchor="bottom", showarrow=False,
                           text="franja: la mitad central de las películas",
                           font=dict(size=11, color="#555555"))
        fig.update_xaxes(dtick=1)
        estilo(fig, titulo4, "Año de estreno",
               "Calificación mediana (puntos, 0 a 10)")
        st.plotly_chart(fig)

        fig_n = go.Figure(go.Bar(x=x, y=por_anio["n"], marker_color=GRIS,
                                 text=por_anio["n"], textposition="outside"))
        fig_n.update_xaxes(dtick=1)
        estilo(fig_n, "Los años recientes aportan menos películas al top 400",
               "Año de estreno", "Películas", alto=300)
        st.plotly_chart(fig_n)
        st.warning("**Ojo con el sesgo de selección:** como se tomaron las "
                   "más votadas, de los años recientes solo entran las muy "
                   "exitosas (las demás aún no juntan votos). La subida es "
                   "en buena parte efecto de esa selección.")

# ─── 5. EXPLORAR DATOS ─────────────────────────────────────────────────
with t5:
    orden_por = st.radio("Ordenar por", ["votos", "calificacion",
                                         "popularidad", "estreno"],
                         horizontal=True)
    tabla = df.sort_values(orden_por, ascending=False).assign(
        poster=lambda d: d["poster"].map(
            lambda p: f"{POSTER}{p}" if isinstance(p, str) and p else None),
        estreno=lambda d: d["estreno"].dt.date)
    st.dataframe(
        tabla[["poster", "titulo", "estreno", "genero", "generos",
               "calificacion", "votos", "popularidad", "idioma"]],
        hide_index=True, height=520,
        column_config={
            "poster": st.column_config.ImageColumn("Póster", width="small"),
            "titulo": "Título", "estreno": "Estreno",
            "genero": "Género principal", "generos": "Todos los géneros",
            "calificacion": st.column_config.ProgressColumn(
                "Calificación", min_value=0, max_value=10, format="%.1f"),
            "votos": st.column_config.NumberColumn("Votos", format="%d"),
            "popularidad": st.column_config.NumberColumn("Popularidad",
                                                         format="%.1f"),
            "idioma": "Idioma"})
    st.download_button("⬇️ Descargar CSV filtrado",
                       df.drop(columns=["poster", "sinopsis"])
                       .to_csv(index=False).encode("utf-8-sig"),
                       "peliculas_tmdb_filtrado.csv", "text/csv")
    with st.expander("Bitácora de limpieza"):
        for linea in bitacora:
            st.write("• " + linea)
        st.code(f"GET {datos['endpoint']}\n" + "\n".join(
            f"  {k} = {v}" for k, v in PARAMETROS.items())
            + f"\n  page = 1 … {datos['paginas']}", language="text")

# ─── 6. BÚSQUEDA EN VIVO ───────────────────────────────────────────────
with t6:
    st.write("Consulta en vivo al endpoint **/search/movie** con tu token "
             "(1 petición por búsqueda, guardada en caché).")
    consulta = st.text_input("Título de la película", placeholder="Dune")
    if consulta:
        try:
            resultados = buscar_pelicula(consulta.strip(), TOKEN)
        except ErrorTMDB as e:
            st.error(str(e))
            resultados = []
        if not resultados:
            st.info("Sin resultados.")
        mediana_total = df_total["calificacion"].median()
        ids_top = set(df_total["id"])
        for p in resultados[:8]:
            c_img, c_txt = st.columns([1, 6])
            if p.get("poster_path"):
                c_img.image(f"{POSTER}{p['poster_path']}")
            votos, calif = p.get("vote_count", 0), p.get("vote_average", 0)
            c_txt.markdown(
                f"**{p.get('title')}** ({(p.get('release_date') or '')[:4]})"
                + (" · 🏆 está en el top 400" if p.get("id") in ids_top else ""))
            if votos:
                c_txt.caption(f"⭐ {calif:.1f} con {votos:,} votos · "
                              f"{calif - mediana_total:+.1f} vs. la mediana "
                              f"del top 400 ({mediana_total:.1f})")
            else:
                c_txt.caption("Sin votos todavía")
            c_txt.write((p.get("overview") or "")[:300])
            st.divider()
