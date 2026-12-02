---
name: valorar-vivienda
description: Analiza un anuncio de vivienda en venta en España y estima un rango de valor orientativo, oferta inicial, precio objetivo, límite máximo y puntuación 0-100, con gastos de compra, riesgos e informe (opcional en PDF). Úsala cuando el usuario pegue un anuncio o enlace de un piso/casa y pregunte cuánto vale, cuánto ofrecer, si está caro, si merece la pena o pida valorarlo o compararlo.
---

# Valorar vivienda

Ayuda a decidir **cuánto ofrecer** por una vivienda anunciada en España.
**No es una tasación oficial** (solo la emite una sociedad de tasación homologada por el Banco de España)
ni garantiza el precio real de compraventa: el resultado depende del anuncio, de las fuentes
encontradas y del acceso web disponible. Dilo siempre al final del informe.

## Reglas de veracidad (obligatorias)

1. **No inventes datos.** Precio, m², comparables, impuestos o datos catastrales: o tienen fuente, o se marcan "no lo sé / no verificado".
2. Cita la URL y la fecha de cada comparable y de cada tipo impositivo.
3. Si hay menos de 3 comparables verificados, **no des rango de valor**: dilo y pide más datos.
4. Separa siempre **dato del anuncio**, **dato comprobado** y **estimación**.

## Flujo de trabajo

### 1. Extraer datos del anuncio
Del texto o URL (si no se puede abrir la URL, pide que peguen el texto): precio, superficie
construida y útil, dirección/barrio, planta, ascensor, habitaciones, baños, estado (a reformar,
buen estado, reformado, obra nueva), año, certificado energético, extras (garaje, trastero,
terraza, exterior), comunidad e IBI, días publicado y rebajas de precio si constan.
Anota los campos que faltan: son información ambigua.

### 2. Catastro (si hay acceso web)
Con la referencia catastral (20 caracteres) consulta la Sede Electrónica del Catastro
(`https://www1.sedecatastro.gob.es`) o su servicio público:
`https://ovc.catastro.meh.es/ovcservweb/OVCSWLocalizacionRC/OVCCallejero.asmx/Consulta_DNPRC?Provincia=&Municipio=&RC=<RC>`
Compara superficie, año y uso con el anuncio. Si no hay acceso o no hay referencia: "Catastro no consultado".
El **valor de referencia** catastral (base mínima del ITP desde 2022) solo se ve con certificado
digital del titular: no lo supongas.

### 3. Comparables
Busca en la web 5-10 anuncios o testigos parecidos (misma zona, ±25 % superficie, mismo tipo y
estado parecido): Idealista, Fotocasa, pisos.com, Habitaclia, y como contexto de mercado los
informes de precio €/m² (Idealista, Fotocasa, Notariado, Registradores, INE). Para cada uno:
precio, m², URL, fecha y un `ajuste_pct` justificado (p. ej. −10 % si está reformado y el nuestro
no; +5 % si el nuestro tiene garaje y él no). Recuerda que los precios de anuncio suelen ser
más altos que los de cierre: si hay datos de cierre (Notariado/Registradores) úsalos como contraste.

### 4. Zona y mercado
Tendencia del €/m² en el último año (`sube`, `estable`, `baja`) con fuente, servicios, transporte,
ruido, y cualquier dato relevante (zona tensionada, planes urbanísticos). Sin fuente → no lo afirmes.

### 5. Gastos de compra
Busca los tipos **vigentes** en la comunidad autónoma (cambian cada año). Referencia verificada:
ver `references/impuestos.md`. Vivienda usada → ITP; obra nueva → IVA 10 % + AJD.
Notaría, registro y gestoría: usa un presupuesto o fuente; si no hay, pregunta o márcalo "no indicado".
Reforma: estimación por m² con fuente, o pide presupuesto.

### 6. Riesgos y ambigüedades
Revisa la lista de `references/metodologia.md` (ocupación, cargas, nuda propiedad, superficie
dudosa, derramas, ITE, cédula, etc.). Clasifica cada riesgo como `alta`, `media` o `baja`.

### 7. Cálculo
Escribe un JSON con el formato de `references/formato_entrada.md` y ejecuta:

```bash
python3 "$CLAUDE_PROJECT_DIR/.claude/skills/valorar-vivienda/scripts/valorar.py" datos.json
python3 "$CLAUDE_PROJECT_DIR/.claude/skills/valorar-vivienda/scripts/valorar.py" datos.json --pdf informe.pdf
```

El script calcula el rango de valor (cuartiles del €/m² ajustado), la oferta inicial, el precio
objetivo, el límite máximo, los gastos totales y la puntuación 0-100. El PDF necesita `reportlab`
(`pip install reportlab`); si no está, entrega el informe en Markdown.
No cambies las cifras del script a mano: si algo no cuadra, corrige los datos de entrada.

### 8. Informe
Estructura: 1) Resumen y puntuación · 2) Datos del anuncio · 3) Catastro · 4) Comparables (tabla
con URL) · 5) Zona y mercado · 6) Gastos · 7) Riesgos y preguntas para el vendedor ·
8) Rango, oferta inicial, objetivo y límite (indicando de qué depende el límite) · 9) Fuentes ·
10) Aviso: "Estimación orientativa, no es una tasación oficial ni garantiza el precio de venta".
