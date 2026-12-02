# Metodología del cálculo

Todo es orientativo y está implementado en `scripts/valorar.py`.

## Rango de valor
1. €/m² de cada comparable = precio / superficie × (1 + ajuste_pct/100).
2. Con ≥ 3 comparables: valor bajo = P25, central = mediana, alto = P75, multiplicados por la superficie del anuncio.
3. Con < 3 comparables: no hay rango ("datos insuficientes").

## Margen de negociación
Base 5 %, y se suma:
- +2 si lleva más de 90 días publicado; +1 por cada rebaja de precio (máx. +3).
- +3 por riesgo de gravedad alta, +1 por riesgo medio.
- +2 si el mercado de la zona `baja`; −2 si `sube`.
- +3 si el precio pedido supera el valor alto.
Se limita a 2 %–15 %.

## Cifras de oferta (referencia = menor entre precio pedido y valor central)
- **Oferta inicial** = referencia × (1 − margen), redondeada a 1.000 € hacia abajo.
- **Precio objetivo** = referencia × (1 − margen/2), redondeado a 1.000 €.
- **Límite máximo** = menor entre precio pedido y valor alto, redondeado a 1.000 € hacia abajo.
  Está **condicionado** a que se aclaren los riesgos altos/medios (nota simple, cargas, ocupación...).
Sin rango de valor: solo se dan gastos y riesgos; no se calculan ofertas.

## Puntuación 0-100
- Precio frente a valor (40): 40 si está un 20 % por debajo del valor central, 20 si coincide, 0 si está un 20 % por encima (lineal).
- Riesgos (25): 25 − 8 por alto − 4 por medio − 1 por bajo (mínimo 0).
- Calidad de datos (15): comparables (≥5: 8, 3-4: 5, <3: 0) + 7 × fracción de campos clave del anuncio presentes.
- Margen de negociación (20): 5 base + 7 si >90 días + 4 por rebaja (máx. 8).
Sin rango de valor, el bloque de precio vale 0 y se avisa de baja fiabilidad.

## Lista de riesgos a revisar
- Ocupación, alquiler en vigor, "sin posesión", "solo inversores", nuda propiedad, cesión de remate o subasta.
- Cargas: hipoteca, embargos, afecciones (pedir **nota simple** al Registro).
- Superficie distinta entre anuncio y Catastro (>10 %), útil vs construida sin indicar.
- Derramas aprobadas o previstas, deudas con la comunidad, ITE/IEE desfavorable.
- Sin cédula de habitabilidad, bajo sin licencia de vivienda, buhardilla no registrada.
- Sin certificado energético, aluminosis, humedades, amianto, instalaciones antiguas.
- Fotos escasas, sin dirección, precio "a consultar", texto contradictorio.
