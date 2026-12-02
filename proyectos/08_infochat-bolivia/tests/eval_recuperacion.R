# =============================================================================
# eval_recuperacion.R — Evalúa la recuperación (v1.0 "tfidf" vs v1.1 "bm25") con el corpus
# sintético. Uso:  Rscript tests/eval_recuperacion.R     (desde la carpeta del proyecto)
# Métricas: Acierto@3 (hay una nota relevante entre las 3 primeras), Cobertura@6 (fracción de
# las notas relevantes halladas entre las 6 primeras), MRR, y Abstención correcta en preguntas
# fuera de tema (no devolver nada => el chat responde "No encontré información suficiente").
# =============================================================================
args <- commandArgs(trailingOnly = FALSE)
f <- sub("^--file=", "", args[grep("^--file=", args)])
if (length(f) == 1) setwd(file.path(dirname(normalizePath(f, winslash = "/")), ".."))
if (nzchar(Sys.getenv("INFOCHAT_FAKELIB"))) .libPaths(c(Sys.getenv("INFOCHAT_FAKELIB"), .libPaths()))
suppressPackageStartupMessages({library(dplyr); library(stringr); library(Matrix)})
source("config.R", encoding = "UTF-8")
for (a in c("limpieza_texto", "base_datos", "embeddings")) source(file.path("R", paste0(a, ".R")), encoding = "UTF-8")
source("tests/corpus_prueba.R", encoding = "UTF-8")
RUTA_MODELO <- tempfile(fileext = ".rds"); Sys.setenv(TZ = ZONA_HORARIA)

corpus <- crear_corpus_prueba(); modelo <- construir_modelo_embeddings(corpus)
refs <- consultas_referencia()
n_rel <- table(corpus$grupo)

evaluar <- function(metodo, mmr, umbral, k = 6) {
  filas <- lapply(refs, function(q) {
    r <- buscar_similares(q$texto, corpus, modelo, k = k, metodo = metodo, umbral = umbral, mmr = mmr)
    if (is.na(q$grupos[1])) return(data.frame(tipo = q$tipo, abst = nrow(r) == 0))
    ok <- which(r$grupo %in% q$grupos)
    data.frame(tipo = q$tipo, hit3 = any(ok <= 3), cob6 = length(ok) / sum(n_rel[q$grupos]),
               mrr = if (length(ok)) 1 / min(ok) else 0)
  })
  d <- bind_rows(filas)
  dentro <- d[d$tipo != "fuera_de_tema", ]
  c(Acierto3 = mean(dentro$hit3), Cobertura6 = mean(dentro$cob6), MRR = mean(dentro$mrr),
    Abstencion = mean(d$abst[d$tipo == "fuera_de_tema"]),
    Parafrasis3 = mean(dentro$hit3[dentro$tipo == "parafrasis"]),
    NombreUnico3 = mean(dentro$hit3[dentro$tipo == "nombre_unico"]))
}

cat("\n== Comparación de métodos (umbral por defecto de cada uno) ==\n")
res <- rbind(
  "v1.0 tfidf+lsa+kw (umbral 0.12)"     = evaluar("tfidf", FALSE, 0.12),
  "v1.1 bm25 sin MMR (umbral 0.12)"     = evaluar("bm25", FALSE, 0.12),
  "v1.1 bm25 + MMR   (umbral 0.12)"     = evaluar("bm25", TRUE, 0.12))
print(round(res, 2))

cat("\n== Barrido de umbral (bm25 + MMR): compromiso acierto vs abstención ==\n")
bar <- t(sapply(c(0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40), function(u) evaluar("bm25", TRUE, u)))
rownames(bar) <- paste("umbral", c(0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40))
print(round(bar[, c("Acierto3", "Cobertura6", "Abstencion")], 2))

cat("\n== Barrido de COBERTURA_MINIMA (bm25 + MMR, umbral", UMBRAL_RELEVANCIA, ") ==\n")
cob <- t(sapply(c(0, 0.25, 0.34, 0.40, 0.50, 0.60, 0.70), function(cm) { COBERTURA_MINIMA <<- cm; evaluar("bm25", TRUE, UMBRAL_RELEVANCIA) }))
rownames(cob) <- paste("cobertura >=", c(0, 0.25, 0.34, 0.40, 0.50, 0.60, 0.70)); print(round(cob[, c("Acierto3", "Cobertura6", "MRR", "Abstencion", "Parafrasis3")], 2))
COBERTURA_MINIMA <- get("COBERTURA_MINIMA", envir = globalenv())
source("config.R", encoding = "UTF-8")   # restaura el valor de config.R para el detalle

cat("\n== Detalle por consulta (bm25 + MMR, umbral = UMBRAL_RELEVANCIA =", UMBRAL_RELEVANCIA, ") ==\n")
for (q in refs) {
  r <- buscar_similares(q$texto, corpus, modelo, k = 3, umbral = UMBRAL_RELEVANCIA)
  cat(sprintf("%-46s [%s] -> %s\n", q$texto, q$tipo, if (!nrow(r)) "(sin resultados)" else paste(r$grupo, round(r$relevancia, 2), collapse = ", ")))
}
