# Carpeta `scripts`

Esta carpeta contiene **scripts auxiliares** del monorepo: automatizaciones de desarrollo, utilidades de mantenimiento, tareas repetitivas (setup, lint, migraciones, generación de datos, etc.) y tooling interno.

- **Propósito principal**: agrupar herramientas de soporte que no pertenecen a una app/agente/pipeline específico, pero facilitan el trabajo del equipo.
- **Recomendación**: documenta cada script (qué hace, parámetros, requisitos, ejemplos de uso) y procura que sean reproducibles (y seguros) en distintos entornos.


## BrasaLand: prediccion de ventas

Implementacion de forecasting mensual mediante Random Forest.

### Scripts

- `sales_forecast.py`: carga, validacion, variables causales y modelo.
- `evaluate_sales_forecast.py`: evaluacion final y exportacion.
- `validate_sales_forecast.py`: seleccion temporal de hiperparametros.
- `plot_sales_forecast.py`: generacion de visualizaciones.

### Eleccion del algoritmo

Se eligio Random Forest frente a XGBoost por el reducido
tamano de la muestra (84 filas supervisadas), la necesidad
de explicabilidad para Finanzas y el tiempo de ajuste disponible.

Se limitaron la profundidad y el tamano minimo de hoja,
con una busqueda de nueve configuraciones y tres folds
temporales. No se comparo empiricamente con XGBoost.

### Metricas del conjunto de prueba

| Metrica | Resultado | Interpretacion |
|---|---:|---|
| MSE | 3,514,804,303.34 USD^2 | Penaliza errores grandes |
| PSI | 2.240983 | Cambio de distribucion entre train y test |
| Gini normalizado | 0.808671 | Capacidad de ordenar los meses por ingresos |
| K2 (R2 provisional) | 0.354218 | Error cuadratico relativo a la media del test |
| RMSE | 59,285.79 USD | Magnitud del error en unidades monetarias |
| MAPE | 6.5034% | Error porcentual absoluto medio |

Un MSE bajo no es suficiente por si solo: no informa
directamente sobre el sesgo, la estabilidad de la
distribucion, la capacidad de ordenacion ni la cobertura
de la banda de variabilidad.

En test, Random Forest mejora el MSE del baseline
solo un 0.28%, presenta un MAPE superior y un sesgo
positivo de 45,354.14 USD.

La cobertura empirica de la banda es del 62.50%.
No constituye un intervalo calibrado al 90%.

K2 se interpreta provisionalmente como R2 porque el
enunciado no define su formula. Esta interpretacion
queda pendiente de confirmacion academica.

### Documentacion y ejecucion

Consultar el [informe tecnico completo](../docs/sales-forecast.md)
para conocer la metodologia, los graficos, las pruebas,
las limitaciones y las instrucciones de reproduccion.

Los scripts de exportacion no sobrescriben resultados
existentes. Para regenerarlos, seguir las instrucciones
del informe en una copia independiente del proyecto.
