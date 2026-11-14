# 📊 Portafolio de Ciencia de Datos y Analítica

Bienvenido a mi repositorio central de **Ciencia de Datos, Machine Learning y Business Intelligence**. Este portafolio reúne una colección estructurada de **50 proyectos prácticos** enfocados en resolver problemas reales mediante el análisis exploratorio, limpieza avanzada de datos, modelado predictivo y visualización ejecutiva.

---

## 🎯 Objetivo del Repositorio
Demostrar dominio técnico y consistencia a través de un flujo de trabajo reproducible, código modular y documentación detallada en cada proyecto, abarcando todo el ciclo de vida del dato: desde la extracción y limpieza hasta el entrenamiento de algoritmos y la toma de decisiones visuales.

## 🛠️ Stack Tecnológico y Herramientas
* **Lenguajes y Consultas:** Python, SQL, DAX, Lenguaje M
* **Análisis y Preprocesamiento:** Pandas, NumPy, SciPy
* **Machine Learning:** Scikit-Learn, XGBoost, LightGBM
* **Visualización y BI:** Power BI, Matplotlib, Seaborn, Plotly
* **Entorno y Control de Versiones:** Jupyter Notebooks, Visual Studio Code, Git y GitHub

---

## 📑 Índice General de Proyectos

Haz clic en el enlace de cada proyecto para acceder directamente a su código fuente, cuadernos, gráficos, métricas y documentación específica:

| N° | Proyecto | Categoría | Descripción corta | Tecnologías | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **01** | [EDA de Ventas](./proyectos/01-eda-ventas/) | EDA | Análisis exploratorio de tendencias comerciales, estacionalidad y productos líderes. | Python, Pandas, Seaborn | ✅ Completado |
| **02** | [Limpieza y Feature Engineering](./proyectos/02-prep-limpieza-creditos/) | Preprocesamiento | Tratamiento de valores nulos, detección de outliers, escalado y balanceo de clases. | Python, Scikit-Learn, Pandas | 🚧 En progreso |
| **03** | [Predicción de Fuga de Clientes](./proyectos/03-ml-sup-prediccion-fuga/) | ML Supervisado | Modelo de clasificación para predecir abandono (Churn) evaluado con F1-Score y ROC-AUC. | Python, XGBoost, Scikit-Learn | ⏳ Pendiente |
| **04** | [Segmentación de Clientes](./proyectos/04-ml-nosup-segmentacion-clientes/) | ML No Supervisado | Agrupamiento (Clustering) mediante K-Means y PCA para definir perfiles de compra. | Python, Scikit-Learn, Plotly | ⏳ Pendiente |
| **05** | [Dashboard Ejecutivo Comercial](./proyectos/05-pbi-dashboard-comercial/) | Power BI | Reporte interactivo con modelado estrella, KPIs dinámicos y análisis YoY. | Power BI, Power Query, DAX | ⏳ Pendiente |
| **06** | *Próximamente...* | — | — | — | ⏳ Pendiente |

*(Esta tabla se actualiza progresivamente hasta completar la meta de 50 proyectos).*

---

## 📂 Arquitectura del Portafolio

Cada subcarpeta dentro de `proyectos/` mantiene una estructura limpia, estandarizada y modular para garantizar que el código sea fácil de leer, auditar y reproducir:

```text
portafolio-ciencia-datos/
├── README.md                              # Portada e índice general del portafolio
├── .gitignore                             # Exclusión de entornos virtuales, secretos y datos pesados
└── proyectos/                             # Colección organizada de proyectos
    ├── 01-eda-ventas/                     # Ejemplo de estructura para Python / ML
    │   ├── config/                        # Archivos de configuración e hiperparámetros
    │   ├── data/
    │   │   ├── raw/                       # Datos originales (excluidos en Git)
    │   │   └── samples/                   # Muestras de datos para reproducibilidad
    │   ├── models/                        # Modelos entrenados ligeros (.pkl / .joblib)
    │   ├── notebooks/                     # Cuadernos Jupyter con el desarrollo paso a paso
    │   ├── outputs/                       # Gráficos, matrices de confusión y reportes
    │   ├── src/                           # Código fuente modular (.py)
    │   ├── tests/                         # Pruebas unitarias
    │   ├── main.py                        # Script principal de ejecución
    │   ├── requirements.txt               # Dependencias exactas del proyecto
    │   └── README.md                      # Documentación, métricas y conclusiones
    │
    ├── 05-pbi-dashboard-comercial/        # Ejemplo de estructura para Power BI
    │   ├── assets/                        # Capturas en alta calidad del dashboard y modelo
    │   ├── dashboard/                     # Archivo principal de Power BI (.pbix)
    │   ├── data/                          # Muestra de datos utilizada en el modelo
    │   └── README.md                      # Explicación de KPIs, medidas DAX e insights
    └── ...
```

---

## 🚀 Cómo explorar o ejecutar este repositorio localmente

1. **Clona el repositorio en tu equipo:**
   ```bash
   git clone https://github.com
   cd portafolio-ciencia-datos
   ```

2. **Navega hacia el proyecto que deseas revisar:**
   ```bash
   cd proyectos/01-eda-ventas
   ```

3. **Sigue las instrucciones internas:**
   Cada proyecto cuenta con su propio `README.md` y archivo `requirements.txt` donde se detallan los pasos exactos para instalar dependencias y ejecutar los scripts o abrir los reportes.

---

## 📫 Contacto Profesional
* **Autor:** Jimmy Callisaya Canaza
* **LinkedIn:** [Mi Perfil de LinkedIn](https://linkedin.com)
* **Correo Electrónico:** [colab.datascience.jimmy@gmail.com
](mailto:colab.datascience.jimmy@gmail.com)
