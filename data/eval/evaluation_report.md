# BrasaLand | Evaluacion de un modelo de regresion

## 1. Resumen ejecutivo

El Random Forest heredado presenta indicios de sobreajuste
y una capacidad de generalizacion temporal limitada.

El RMSE medio de entrenamiento es 17.526,07 USD, frente
a 37.911,05 USD en validacion temporal recursiva.

A pesar de esta brecha, el modelo supera al baseline
estacional en los cinco folds, tanto en MAE como en RMSE.

Se recomienda evaluar una regularizacion adicional antes
de considerar su uso operativo en decisiones de compra.

## 2. Contexto empresarial

BrasaLand consolida las ventas mensuales de 14 restaurantes
ubicados en Colombia y Florida.

Segun el briefing oficial:

- Mariana (CEO) necesita anticipar las ventas y detectar
  meses de bajo desempeno.
- Felipe (Operaciones) necesita planificar compras de insumos.
- Lucia (Procurement) necesita anticipar variaciones del
  precio de la carne segun el volumen proyectado.

Fuente:
[Briefing oficial de BrasaLand](https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/sales-forecasting/brasaland/brasaland-BRIEFING.es.md).

## 3. Dataset y modelo evaluado

- Dataset: `data/raw/brasaland_sales.csv`.
- Variable objetivo: `revenue_usd`.
- Mercado: `consolidated`.
- Frecuencia: mensual.
- Periodo total: enero de 2016 a diciembre de 2025.
- Entrenamiento: 96 meses, 2016-2023.
- Test reservado: 24 meses, 2024-2025.
- Algoritmo: Random Forest Regressor.
- Semilla: 42.
- Numero de arboles: 300.
- Profundidad maxima: 3.
- Minimo de muestras por hoja: 5.

El modelo estima crecimiento interanual y reconstruye
las ventas en USD utilizando el lag de doce meses.

Se mantienen los hiperparametros y las ocho features
causales del proyecto anterior.

No se realiza una nueva evaluacion del test reservado.

## 4. Validacion cruzada temporal

Se utiliza `TimeSeriesSplit(n_splits=5, test_size=12)`
exclusivamente sobre los 96 meses de entrenamiento.

Las ventanas de entrenamiento son expansivas y las
ventanas de validacion tienen doce meses consecutivos.

| Fold | Entrenamiento | Meses | Filas supervisadas | Validacion |
|---|---|---:|---:|---|
| 1 | 2016-2018 | 36 | 24 | 2019 |
| 2 | 2016-2019 | 48 | 36 | 2020 |
| 3 | 2016-2020 | 60 | 48 | 2021 |
| 4 | 2016-2021 | 72 | 60 | 2022 |
| 5 | 2016-2022 | 84 | 72 | 2023 |

No se aplica shuffle ni se mezclan observaciones futuras
con el entrenamiento de cada fold.

Los doce primeros meses de cada ventana se utilizan como
historia inicial para construir las variables causales.

Cada modelo se ajusta exclusivamente con su ventana
de entrenamiento correspondiente.

## 5. Prevencion de fuga de informacion

Las variables utilizadas son:

- `month_sin` y `month_cos`.
- `lag_1`, `lag_2`, `lag_3` y `lag_12`.
- `rolling_mean_3` y `rolling_mean_12`.

Para predecir el mes t, los lags y las medias rodantes
utilizan exclusivamente informacion anterior a t.

Durante la validacion recursiva, las predicciones se
incorporan al historial en lugar de las ventas reales
de los meses de validacion.

El diagnostico adicional a un paso utiliza observaciones
reales anteriores al mes predicho, sin reajustar el modelo.
Este escenario no equivale a un pronostico de doce meses
desde un origen fijo.

Las pruebas unitarias verifican el orden cronologico,
la ausencia de solapamiento dentro de cada fold y la
invariancia de las features ante cambios futuros.

## 6. Metricas de regresion

MAE mide la magnitud absoluta media del error:

    MAE = mean(abs(y_pred - y_real))

RMSE penaliza con mayor intensidad los errores grandes:

    RMSE = sqrt(mean((y_pred - y_real)^2))

Ambas metricas se expresan en USD y se calculan sobre
las ventas reconstruidas, no sobre el crecimiento relativo.

### Resultados por fold

| Fold | MAE train | RMSE train | MAE validacion | RMSE validacion |
|---|---:|---:|---:|---:|
| 1 | 10513.90 | 13545.61 | 32766.15 | 39543.69 |
| 2 | 13668.17 | 17288.60 | 28288.05 | 34560.62 |
| 3 | 14868.17 | 18346.47 | 25737.55 | 32453.71 |
| 4 | 14963.25 | 18815.92 | 24185.30 | 29411.25 |
| 5 | 15659.26 | 19633.73 | 46371.36 | 53585.99 |

### Media y desviacion estandar muestral

| Metrica | Entrenamiento | Validacion recursiva |
|---|---:|---:|
| MAE | 13934.55 +/- 2041.83 | 31469.68 +/- 8941.24 |
| RMSE | 17526.07 +/- 2381.15 | 37911.05 +/- 9508.21 |

Los resultados corresponden a medias de metricas por fold.
La desviacion estandar se calcula con ddof=1.

No representan intervalos de confianza independientes.

## 7. Justificacion empresarial de las metricas

Se selecciona RMSE como metrica principal de evaluacion
porque penaliza especialmente las desviaciones grandes
que pueden comprometer la planificacion de compras,
la negociacion con proveedores y las previsiones de ventas.

MAE se mantiene como metrica complementaria por su
interpretacion directa en USD de error absoluto medio.

Una sobreestimacion podria provocar compras excesivas,
costes de almacenamiento y merma de productos perecederos.

Una infraestimacion podria provocar compras insuficientes,
quiebres de stock y oportunidades de venta perdidas.

Estas consecuencias son inferencias operativas coherentes
con las necesidades descritas en el briefing, no costes
monetarios observados en el dataset.

El briefing no especifica cual de las dos direcciones
tiene un coste superior ni proporciona ponderaciones.

Por ello, no se afirma una asimetria de costes demostrada.
RMSE y MAE penalizan ambos signos de forma simetrica.

Si Felipe y Lucia cuantifican los costes por direccion,
se recomienda incorporar una funcion de perdida asimetrica.

## 8. Analisis del sesgo

Se define el error firmado como prediccion menos realidad.

El sesgo medio de validacion es -13360.23 USD, con una
desviacion estandar de 24999.10 USD entre folds.

El signo cambia entre distintos periodos.

| Componente del MAE | USD | Proporcion |
|---|---:|---:|
| Sobreestimacion | 9054.73 | 28.77% |
| Infraestimacion | 22414.95 | 71.23% |
| Total | 31469.68 | 100% |

La infraestimacion concentra la mayor parte del error
absoluto observado durante esta validacion.

Estos porcentajes describen magnitudes de error, no
frecuencias de meses ni costes empresariales efectivos.

## 9. Comparacion con el baseline estacional

El baseline repite las ventas del mismo mes del ano anterior.

| Metrica | Random Forest | Baseline | Reduccion |
|---|---:|---:|---:|
| MAE medio | 31469.68 | 38971.46 | 19.25% |
| RMSE medio | 37911.05 | 45408.01 | 16.51% |

El modelo supera al baseline en los cinco folds para
ambas metricas.

Las reducciones se calculan sobre las medias por fold.

## 10. Estabilidad temporal

El RMSE de validacion varia entre 29411.25 USD en 2022
y 53585.99 USD en 2023.

Su desviacion estandar equivale aproximadamente al 25.08%
de su media. En MAE, esta relacion es del 28.41%.

El modelo aporta valor frente al baseline, pero no presenta
una estabilidad temporal suficientemente uniforme.

El ano 2023 es el periodo de mayor error para ambos
modelos, lo que sugiere que las condiciones del periodo
tambien pueden contribuir a la dificultad predictiva.

No se demuestra que el deterioro sea causado exclusivamente
por sobreajuste o por un cambio estructural.

## 11. Curvas de aprendizaje

![Curvas de aprendizaje temporales](learning_curve.png)

Se evaluan cinco tamanos de historia: 24, 27, 30, 33 y
36 meses, equivalentes a 12, 15, 18, 21 y 24 filas
supervisadas despues del periodo inicial de lags.

Cada tamano se evalua en los mismos cinco origenes
temporales, manteniendo fijas las ventanas de validacion.

Las ventanas historicas son contiguas y anidadas,
terminando inmediatamente antes de cada validacion.

Las bandas representan media +/- una desviacion estandar
muestral entre folds, no intervalos de confianza.

| Meses | MAE train | MAE val | RMSE train | RMSE val |
|---|---:|---:|---:|---:|
| 24 | 20350.01 | 31993.28 | 24160.73 | 38088.16 |
| 27 | 16702.78 | 31112.45 | 20406.24 | 37446.19 |
| 30 | 15893.27 | 31829.65 | 19284.97 | 38223.91 |
| 33 | 15620.29 | 32726.40 | 19069.39 | 39355.35 |
| 36 | 14866.88 | 32238.87 | 18419.59 | 38693.62 |

Al aumentar la historia de 24 a 36 meses:

- MAE de entrenamiento disminuye un 26.94%.
- RMSE de entrenamiento disminuye un 23.76%.
- MAE de validacion aumenta un 0.77%.
- RMSE de validacion aumenta un 1.59%.

El error de entrenamiento mejora, mientras que el error
de validacion permanece aproximadamente estancado.

La brecha de RMSE aumenta desde 13927.43 hasta
20274.03 USD.

La curva muestra indicios de sobreajuste y no una
convergencia clara de los errores.

La historia maxima comun a los cinco folds es de 36 meses.
Por tanto, la curva no permite extrapolar directamente
su comportamiento hasta los 96 meses disponibles.

## 12. Diagnostico comparable a un paso

Para comprobar si la brecha se explica principalmente
por la acumulacion de errores recursivos, se compara
el RMSE medio en tres escenarios.

| Escenario | RMSE medio USD |
|---|---:|
| Entrenamiento a un paso | 17526.07 |
| Validacion a un paso | 37798.37 |
| Validacion recursiva | 37911.05 |

Brecha de generalizacion a un paso: 20272.30 USD.

Diferencia adicional asociada al escenario recursivo:
112.68 USD.

La mayor parte de la brecha persiste incluso cuando
se utilizan observaciones anteriores reales.

La recursividad no explica por si sola la diferencia
entre entrenamiento y validacion.

## 13. Diagnostico final

**Clasificacion: indicios de sobreajuste y generalizacion
temporal limitada.**

La clasificacion se fundamenta en:

1. Una brecha persistente entre entrenamiento y validacion.
2. Curvas de aprendizaje sin mejora clara en validacion.
3. Variabilidad relevante entre los cinco folds.
4. Persistencia de la brecha en el diagnostico a un paso.

No se identifica un patron dominante de underfitting.

El modelo conserva utilidad predictiva porque supera
al baseline estacional en todos los folds.

Los cambios temporales y el reducido volumen de datos
supervisados tambien pueden contribuir a los resultados.

## 14. Accion correctiva especifica

Evaluar una regularizacion adicional del Random Forest:

| Hiperparametro | Actual | Candidato |
|---|---:|---:|
| n_estimators | 300 | 300 |
| max_depth | 3 | 2 |
| min_samples_leaf | 5 | 8 |
| random_state | 42 | 42 |

Reducir la profundidad y aumentar el minimo de muestras
por hoja limita la complejidad de las particiones.

Comparar el candidato con el modelo congelado y con
el baseline utilizando las mismas cinco ventanas temporales.

Criterios propuestos:

- Reducir el RMSE medio de validacion.
- Reducir la brecha entre entrenamiento y validacion.
- Controlar la dispersion del RMSE entre folds.
- No deteriorar el MAE ni agravar el sesgo operativo.
- Mantener una ventaja frente al baseline estacional.

Una brecha menor no sera suficiente si aumenta el
error de validacion.

La accion es una propuesta para un experimento posterior,
no una mejora ya demostrada ni aplicada al modelo original.

Como los folds ya se utilizaron para evaluar y seleccionar
modelos, cualquier mejora debera confirmarse posteriormente
con nuevas observaciones temporales independientes.

## 15. Pruebas y reproducibilidad

Entorno Python 3.11.9, gestionado mediante uv y uv.lock.

Preparacion:

    uv sync --locked --python 3.11.9

Evaluador:

    uv run --locked python -m scripts.evaluate_regression_model

El evaluador realiza 30 ajustes: cinco para validacion
cruzada y veinticinco para las curvas de aprendizaje.

Comprueba el SHA-256 del dataset oficial y evita
sobrescribir los artefactos existentes.

Para regenerar los resultados, ejecutar en un worktree
independiente sin los cinco artefactos generados.

Pruebas:

    uv run --locked python -m pytest tests/pipelines/test_sales_forecast.py tests/pipelines/test_regression_model_eval.py -q

Resultado local verificado: 16 pruebas aprobadas,
ocho heredadas y ocho nuevas.

La verificacion en GitHub Actions queda pendiente
hasta publicar la rama y comprobar la ejecucion remota.

## 16. Evidencias y entregables

- [Modelo heredado](../../scripts/sales_forecast.py).
- [Evaluador reproducible](../../scripts/evaluate_regression_model.py).
- [Pruebas unitarias](../../tests/pipelines/test_regression_model_eval.py).
- [Metricas por fold](cv_metrics.csv).
- [Resumen de validacion](cv_summary.csv).
- [Metricas de aprendizaje](learning_curve_metrics.csv).
- [Resumen de aprendizaje](learning_curve_summary.csv).
- [Grafica de aprendizaje](learning_curve.png).

## 17. Conclusion

El modelo presenta indicios de sobreajuste y estabilidad
temporal limitada, aunque mejora al baseline estacional.

Se propone incrementar la regularizacion y verificar
la mejora mediante validacion temporal.

RMSE es la metrica principal por su sensibilidad a
desviaciones grandes; MAE complementa la interpretacion
empresarial y el analisis de errores por direccion.

No se modifica el modelo heredado ni se reutiliza el
test final para ajustar hiperparametros.
