# =============================================================================
# app.R - Punto de entrada. En RStudio: abrir este archivo y pulsar "Run App",
# o en la consola: shiny::runApp()
# =============================================================================
if (!exists("INFOCHAT_CARGADO")) source("global.R", encoding = "UTF-8")
source("ui.R", local = TRUE, encoding = "UTF-8")
source("server.R", local = TRUE, encoding = "UTF-8")
shinyApp(ui, server)
