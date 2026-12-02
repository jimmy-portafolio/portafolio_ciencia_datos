test_that("una etiqueta que sube en 24 h aparece primero; una constante no", {
  ahora <- Sys.time(); fr <- function(h) fmt_ts(ahora - h * 3600)
  df <- data.frame(
    fecha_ref = c(fr(1), fr(2), fr(3), fr(60), fr(70), fr(80), fr(90), fr(100)),
    etiquetas = c("terremoto; chile", "terremoto; economía", "terremoto; economía", "economía; gas", "economía; gas",
                  "economía", "economía; gas", "economía"), stringsAsFactors = FALSE)
  t <- tendencias_etiquetas(df, horas = 24, ahora = ahora)
  expect_equal(t$etiqueta[1], "terremoto")
  expect_gt(t$razon[1], 1)
  expect_lt(t$razon[t$etiqueta == "economía"], t$razon[1])
})

test_that("sin etiquetas devuelve una tabla vacía, no un error", {
  expect_equal(nrow(tendencias_etiquetas(data.frame(fecha_ref = fmt_ts(Sys.time()), etiquetas = NA_character_))), 0)
  expect_equal(nrow(tendencias_etiquetas(NULL)), 0)
})
