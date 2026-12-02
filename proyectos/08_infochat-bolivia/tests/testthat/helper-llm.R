# Ayudas para probar el chat con modelos FALSOS
esperar <- function(p, max_s = 10) {
  val <- NULL; hecho <- FALSE; t0 <- Sys.time()
  promises::then(p, function(x) { val <<- x; hecho <<- TRUE }, function(e) { val <<- e; hecho <<- TRUE })
  while (!hecho && as.numeric(difftime(Sys.time(), t0, units = "secs")) < max_s) later::run_now(0.02)
  expect_true(hecho, info = "la promesa debe cumplirse"); val
}
con_llm_falso <- function(chat_falso, codigo) {                 # sustituye crear_chat_llm y finge que hay clave
  g <- globalenv(); o <- list(c = g$crear_chat_llm, l = g$llm_configurado)
  on.exit({assign("crear_chat_llm", o$c, envir = g); assign("llm_configurado", o$l, envir = g)})
  assign("crear_chat_llm", function(...) chat_falso, envir = g); assign("llm_configurado", function() TRUE, envir = g)
  force(codigo)
}

