# BrasaLand | Sales Forecasting

## 1. Objetivo de negocio

Desarrollar un modelo de Machine Learning para predecir los
ingresos mensuales consolidados de BrasaLand y apoyar la
planificacion financiera, operativa y comercial.

El contexto academico describe una cadena de 14 restaurantes
con operaciones en Colombia y Florida. Los ingresos se
expresan en USD y el dataset contiene observaciones consolidadas.

## 2. Dataset oficial

- [Dataset oficial de 4Geeks Academy](https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/sales-forecasting/brasaland/brasaland_sales.csv).
- [Contexto academico](https://github.com/4GeeksAcademy/ai-engineering-syllabus/tree/main/content/contexts/sales-forecasting).
- [Copia local del dataset](../data/raw/brasaland_sales.csv).
- 120 observaciones mensuales.
- Enero de 2016 a diciembre de 2025.
- Dataset sintetico oficial generado con semilla 42.
- Sin regeneracion ni modificaciones del archivo original.
- La fuente remota apunta a main; la copia utilizada se identifica mediante SHA256.

SHA256:

    a3e082d2a7161ef03b97c681e80083d952c6fc2629b54bfe994f144660fa130d

| Columna | Tipo | Descripcion |
|---|---|---|
| month | Fecha | Primer dia del mes |
| revenue_usd | Float | Ingresos mensuales en USD |
| covers_served | Integer | Clientes atendidos |
| avg_ticket_usd | Float | Ticket medio en USD |
| market | String | Mercado consolidado |

## 3. Calidad y preprocesamiento

Se verificaron columnas, tipos numericos, valores positivos
y finitos, continuidad temporal, orden cronologico y
ausencia de duplicados y valores nulos.

No fue necesario imputar valores ni eliminar observaciones
por problemas de calidad.

El dataset original se conserva intacto.

No se aplica escalado porque Random Forest utiliza
divisiones basadas en umbrales y no requiere normalizacion
de magnitudes como los modelos basados en distancias.

## 4. Division temporal

| Conjunto | Periodo | Meses |
|---|---|---:|
| Train | 2016-01 a 2023-12 | 96 |
| Test | 2024-01 a 2025-12 | 24 |

Division cronologica sin shuffle.

Los primeros 12 meses proporcionan el historial necesario
para construir las variables retardadas.

La matriz supervisada final contiene 84 filas y 8 variables.

El test se reserva exclusivamente para la evaluacion final.

## 5. Analisis exploratorio

El analisis se realizo exclusivamente sobre train.

- Ingreso mensual medio: 605,467.69 USD.
- Desviacion estandar: 87,310.20 USD.
- Enero: 16.56% por debajo de la media de su propio ano.
- Diciembre: 22.18% por encima de la media de su propio ano.
- Autocorrelacion con lag de 12 meses: 0.9355.

Estos resultados respaldan el uso de variables estacionales
y retardos anuales.

## 6. Feature engineering causal

| Variable | Descripcion |
|---|---|
| month_sin | Codificacion ciclica del mes |
| month_cos | Codificacion ciclica del mes |
| lag_1 | Ingreso del mes anterior |
| lag_2 | Ingreso de dos meses antes |
| lag_3 | Ingreso de tres meses antes |
| lag_12 | Ingreso del mismo mes del ano anterior |
| rolling_mean_3 | Media de los tres meses anteriores |
| rolling_mean_12 | Media de los doce meses anteriores |

Todas las variables historicas utilizan exclusivamente
informacion anterior al mes que se predice.

No se utilizan covers_served ni avg_ticket_usd contemporaneos
porque sus valores futuros no estarian disponibles al
emitir el pronostico.

La variable market es constante y no aporta capacidad
discriminativa en este dataset.

## 7. Seleccion del modelo

Se selecciono RandomForestRegressor por:

- Capacidad de representar relaciones no lineales.
- Flexibilidad para trabajar con variables temporales.
- Ausencia de necesidad de escalado.
- Control de complejidad mediante profundidad y tamano de hoja.
- Disponibilidad de medidas de importancia de variables.

El reducido tamano de la muestra aconseja limitar la
complejidad. Random Forest no garantiza por si mismo
una mejor generalizacion que un modelo sencillo.

### Variable objetivo

Se compararon la prediccion directa de ingresos y la
prediccion del crecimiento interanual relativo.

La estrategia seleccionada utiliza:

    growth_t = revenue_t / revenue_(t-12) - 1

La reconstruccion de ingresos se realiza mediante:

    forecast_t = history_(t-12) * (1 + predicted_growth_t)

Esto ayuda a representar el crecimiento sin depender
exclusivamente de la extrapolacion de niveles absolutos
mediante arboles.

### Comparacion experimental inicial

| Estrategia | MSE (USD^2) | MAPE |
|---|---:|---:|
| RF crecimiento relativo | 1.674516e9 | 4.99% |
| RF prediccion directa | 3.044774e9 | 6.10% |
| Baseline estacional | 3.209138e9 | 7.02% |

Resultados del experimento exploratorio previo al test,
con 300 arboles, profundidad 5 y minimo de 3 muestras
por hoja para ambos Random Forest.

El script permanente reproduce la busqueda de
hiperparametros de la estrategia relativa seleccionada.

## 8. Validacion temporal e hiperparametros

Tres ventanas expansivas con horizonte de 24 meses
y origen fijo en cada fold.

| Fold | Entrenamiento | Validacion |
|---|---|---|
| 1 | 2016-2019 | 2020-2021 |
| 2 | 2016-2020 | 2021-2022 |
| 3 | 2016-2021 | 2022-2023 |

Nueve combinaciones:

- max_depth: 3, 5, 7.
- min_samples_leaf: 2, 3, 5.

Total: 27 entrenamientos.

Criterio de seleccion: MSE medio de los folds.

| Hiperparametro | Valor |
|---|---:|
| n_estimators | 300 |
| max_depth | 3 |
| min_samples_leaf | 5 |
| random_state | 42 |
| n_jobs | -1 |

Resultados de validacion:

- MSE medio: 1,232,953,064.45 USD^2.
- RMSE medio por fold: 35,047.79 USD.
- MAPE medio: 4.27%.
- Reduccion de MSE frente al baseline: 61.58%.

Los folds se solapan parcialmente y no son independientes.

[Resultados de seleccion](../reports/sales_forecast/model_selection.csv).

Los hiperparametros quedaron congelados antes del test.

## 9. Estrategia de forecasting

Pronostico recursivo de origen fijo, con informacion
disponible hasta diciembre de 2023.

Cada prediccion se incorpora al historial utilizado
para calcular las variables de los meses posteriores.

No se incorporan ingresos reales de 2024 o 2025
durante la generacion del pronostico.

El baseline estacional repite recursivamente el ingreso
de doce meses antes, sin acceder a valores reales futuros.

## 10. Evaluacion final

| Metrica | Random Forest | Baseline estacional |
|---|---:|---:|
| MSE (USD^2) | 3,514,804,303.34 | 3,524,770,092.82 |
| RMSE (USD) | 59,285.79 | 59,369.77 |
| MAE (USD) | 48,937.27 | 48,253.61 |
| MAPE | 6.5034% | 6.0617% |
| R2 | 0.354218 | 0.352387 |
| Gini normalizado | 0.808671 | 0.585700 |
| Sesgo (USD) | +45,354.14 | -43,576.44 |

### MSE

Media de los errores cuadrados entre ingresos reales
y predichos. Penaliza especialmente los errores grandes.

El modelo reduce el MSE del baseline en un 0.28%.
La mejora es marginal.

### RMSE, MAE y MAPE

RMSE expresa la raiz del MSE en USD.

MAE mide el error absoluto medio en USD.

MAPE mide el error porcentual absoluto medio.

El Random Forest presenta un MAPE de 6.50%, superior
al 6.06% del baseline. No supera al baseline en todas
las metricas.

### PSI

Population Stability Index compara la distribucion
de ingresos reales de train y test.

Se utilizan cinco intervalos definidos mediante
cuantiles de train, con suavizado aditivo de 0.5
observaciones por intervalo.

    PSI = sum((p_test - p_train) * ln(p_test / p_train))

Resultado: 2.240983.

Indica un desplazamiento importante de la distribucion
respecto a los umbrales heurísticos habituales.

No demuestra por si solo un cambio en la relacion
entre predictores y objetivo.

22 de los 24 meses de test pertenecen al intervalo
superior definido por los cuantiles de train.

### Gini normalizado

Se calcula mediante la concentracion de ingresos reales
ordenados por las predicciones, normalizada respecto
a la concentracion obtenida con un orden perfecto.

Se utilizan rangos promedio para resolver empates.

Un valor de 1 representa un orden perfecto, 0 una
prediccion constante y -1 un orden completamente inverso,
siempre que el denominador sea distinto de cero.

El Random Forest obtiene 0.808671 frente a 0.585700
del baseline, indicando una mejor capacidad de ordenar
los meses segun sus ingresos.

### K2 Score: interpretacion provisional

El enunciado solicita K2 Score sin especificar su
definicion matematica.

Para esta entrega se interpreta provisionalmente
como el coeficiente de determinacion R2.

    R2 = 1 - SSE / SST

Resultado: 0.354218.

La suma de errores cuadrados es aproximadamente un 35.42%
menor que la obtenida al utilizar la media del test
como referencia matematica.

La equivalencia terminologica es un supuesto pendiente
de confirmacion academica, no una identidad matematica
establecida entre K2 y R2.

## 11. Predicciones y rango de variabilidad

![Forecast mensual](../reports/sales_forecast/01_sales_forecast.png)

La banda se construye mediante el percentil 90 de los
errores absolutos obtenidos en la validacion temporal,
sin utilizar los errores de test para determinar su amplitud.

Se agrupan 72 errores en dos horizontes:

| Horizonte | Semiamplitud |
|---|---:|
| Meses 1-12 | 50,222.46 USD |
| Meses 13-24 | 66,728.10 USD |

Cobertura observada:

- 2024: 8 de 12 meses.
- 2025: 7 de 12 meses.
- Total: 15 de 24 meses (62.50%).

Los folds se solapan y se utilizaron para seleccionar
el modelo. La banda es descriptiva y no constituye
un intervalo de prediccion calibrado al 90%.

## 12. Analisis de errores

![Errores mensuales](../reports/sales_forecast/02_monthly_errors.png)

El modelo sobreestima los ingresos en 22 de los 24 meses.

El sesgo medio positivo de 45,354.14 USD indica
una tendencia sistematica a sobreestimar.

Los nueve meses fuera de la banda de variabilidad
corresponden a sobreestimaciones.

## 13. Cambio de distribucion

![Distribucion PSI](../reports/sales_forecast/03_psi_distribution.png)

El crecimiento de los ingresos contribuye al desplazamiento
observado entre train y test.

Se recomienda monitorizar el rendimiento y estudiar
reentrenamientos periodicos cuando existan nuevas
observaciones reales disponibles.

## 14. Interpretabilidad

![Importancia de variables](../reports/sales_forecast/04_feature_importance.png)

La variable lag_12 presenta la mayor importancia
basada en impureza (26.82%), seguida de lag_3 (18.92%).

Las importancias describen el comportamiento del modelo.
No demuestran causalidad economica y pueden verse
afectadas por la correlacion entre predictores.

## 15. Pruebas unitarias

[Pruebas del pipeline](../tests/pipelines/test_sales_forecast.py).

Ocho pruebas cubren la carga del dataset, division
temporal, matriz de entrenamiento, causalidad de
variables, ventanas moviles, pronostico recursivo,
fechas invalidas y baseline estacional.

## 16. Reproducibilidad

- Python 3.11.9.
- uv como gestor de dependencias.
- pandas, numpy, scikit-learn y matplotlib.
- pytest para pruebas automatizadas.
- Semilla fija: 42.
- Dependencias bloqueadas mediante uv.lock.

Desde la raiz del proyecto:

    uv sync --locked
    uv run --locked python -m scripts.sales_forecast
    uv run --locked python -m pytest tests/pipelines/test_sales_forecast.py -v -p no:cacheprovider

Los resultados generados se incluyen en el repositorio.

Los scripts protegen los archivos existentes y rechazan
sobrescribirlos.

Para reproducir las exportaciones, utilizar una copia
independiente del proyecto y preservar el directorio
reports/sales_forecast existente bajo otro nombre antes
de ejecutar, en este orden:

    uv run --locked python -m scripts.evaluate_sales_forecast
    uv run --locked python -m scripts.validate_sales_forecast
    uv run --locked python -m scripts.plot_sales_forecast

No es necesario modificar Docker, bases de datos,
credenciales ni servicios de la aplicacion.

## 17. Resultados exportados

- [Metricas JSON](../reports/sales_forecast/metrics.json).
- [Predicciones mensuales](../reports/sales_forecast/predictions.csv).
- [Distribucion PSI](../reports/sales_forecast/psi_distribution.csv).
- [Importancia de variables](../reports/sales_forecast/feature_importance.csv).
- [Errores de validacion](../reports/sales_forecast/validation_errors.csv).
- [Seleccion del modelo](../reports/sales_forecast/model_selection.csv).

## 18. Conclusiones y limitaciones

El modelo captura la estacionalidad anual y presenta
una buena capacidad relativa para ordenar los meses
segun sus ingresos.

Sin embargo, la mejora del MSE frente al baseline
en test es marginal, el MAPE es superior y existe
un sesgo positivo importante.

La mejora obtenida durante la validacion no se
traslada con la misma intensidad al conjunto de test.

El reducido volumen de datos, el horizonte recursivo,
el desplazamiento de la distribucion y la ausencia
de predictores futuros adicionales limitan el rendimiento.

Se recomienda conservar el baseline como referencia
operativa, monitorizar errores y evaluar futuras mejoras
con nuevas ventanas temporales independientes.

El modelo constituye una base experimental reproducible,
no una garantia de ingresos futuros ni una validacion
suficiente para sustituir por si solo el proceso de
planificacion financiera.

No se modificaron los hiperparametros ni las bandas
de variabilidad despues de observar los resultados de test.
