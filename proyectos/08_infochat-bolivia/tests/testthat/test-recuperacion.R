corpus <- crear_corpus_prueba(); modelo <- construir_modelo_embeddings(corpus)
buscar <- function(q, ...) buscar_similares(q, corpus, modelo, k = 6, ...)

test_that("consultas directas devuelven una nota del grupo correcto entre las 3 primeras", {
  for (q in consultas_referencia()) {
    if (is.na(q$grupos[1]) || q$tipo == "parafrasis") next
    r <- buscar(q$texto)
    expect_true(any(utils::head(r$grupo, 3) %in% q$grupos), info = q$texto)
  }
})

test_that("un nombre propio que aparece una sola vez es encontrable (defecto de la v1.0)", {
  r <- buscar("¿Qué se sabe de Fundamax?")
  expect_gt(nrow(r), 0)
  expect_true(grepl("Fundamax", paste(r$titulo[1], r$contenido[1]), ignore.case = TRUE))
})

test_that("las preguntas fuera de tema se abstienen (devuelven 0 notas)", {
  for (q in consultas_referencia()) if (is.na(q$grupos[1])) expect_equal(nrow(buscar(q$texto)), 0, info = q$texto)
})

test_that("la expansión de sinónimos recupera una paráfrasis sin duplicar términos", {
  t <- tokens_consulta("costo de vida y alimentos más caros")
  expect_equal(length(t), length(unique(t)))
  r <- buscar("costo de vida y alimentos más caros")
  expect_true("precios" %in% r$grupo)
})

test_that("el bono de actualidad solo reordena: no rescata notas irrelevantes", {
  r <- buscar("terremoto en Taiwán")
  expect_equal(nrow(r), 0)
})

test_that("MMR no pierde la nota más relevante", {
  a <- buscar("importación de gas natural", mmr = FALSE); b <- buscar("importación de gas natural", mmr = TRUE)
  expect_equal(a$titulo[1], b$titulo[1])
})
