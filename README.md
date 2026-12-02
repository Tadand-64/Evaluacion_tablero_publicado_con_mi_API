# Tablero TMDB · ¿Cómo califica el público a las películas más vistas?

Tablero en Streamlit que consume la API de **TMDB (The Movie Database)** con llave
y analiza las 400 películas más votadas estrenadas de 2015 a 2024.

- App publicada: https://TU-APP.streamlit.app  ← (cámbialo por tu liga)
- Herramientas de Visualización · Unidad III · UPQ

## Correr en local

```bash
python -m venv venv
# Windows: venv\Scripts\activate     Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
```

Crea `.streamlit/secrets.toml` (usa `secrets.toml.ejemplo` como guía):

```toml
tmdb_token = "tu-token-de-tmdb"
```

```bash
streamlit run app.py
```

(En local también funciona con un `token.txt` en la carpeta; está en `.gitignore`.)

## Qué tiene

- Filtros: año, género, mínimo de votos e idioma
- 5 indicadores con `st.metric`
- Pestañas: Distribución, Comparación, Relación, Evolución, Explorar datos (con pósters y CSV) y Buscar en TMDB (búsqueda en vivo)
- Consulta a la API con `@st.cache_data` (12 h) y mensajes claros si falta el token, falla la API o no hay datos

El token se obtiene gratis en https://www.themoviedb.org/settings/api
(sirve el «Token de acceso de lectura» o la «Clave de la API»).

Este producto usa la API de TMDB, pero no está avalado ni certificado por TMDB.
