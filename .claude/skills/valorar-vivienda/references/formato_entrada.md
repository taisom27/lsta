# Formato del JSON de entrada

Los campos desconocidos se ponen a `null` (nunca inventados).

```json
{
  "anuncio": {
    "titulo": "Piso en Calle Ejemplo, Os Mallos",
    "url": "https://...",
    "precio": 165000,
    "superficie_m2": 80,
    "habitaciones": 3,
    "banos": 1,
    "planta": "3",
    "ascensor": true,
    "estado": "buen estado",
    "obra_nueva": false,
    "ano_construccion": 1975,
    "certificado_energetico": "E",
    "extras": ["trastero"],
    "dias_publicado": 120,
    "rebajas": 1
  },
  "comparables": [
    {"precio": 170000, "superficie_m2": 85, "ajuste_pct": -5, "url": "https://...", "fecha": "2026-12-01", "nota": "reformado"}
  ],
  "zona": {"tendencia": "estable", "fuente": "https://..."},
  "gastos": {
    "itp_pct": 8,
    "iva_pct": null,
    "ajd_pct": null,
    "comision_pct": 0,
    "notaria": 900,
    "registro": 500,
    "gestoria": 350,
    "reforma": 0
  },
  "riesgos": [
    {"descripcion": "Derrama de fachada sin confirmar", "gravedad": "media"}
  ],
  "informe": {
    "resumen": "Texto libre para el PDF",
    "zona": "...",
    "catastro": "...",
    "fuentes": ["https://..."]
  }
}
```

- `estado`: `a reformar`, `buen estado`, `reformado` u `obra nueva`.
- `tendencia`: `sube`, `estable`, `baja` o `null`.
- Obra nueva: rellena `iva_pct` y `ajd_pct` y deja `itp_pct` a `null`.
- `comision_pct`: comisión que paga el comprador (en España suele pagarla el vendedor; si no consta, 0 y anótalo).
