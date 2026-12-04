# Fixtures

- `per-monitor-background-before-atelier.qml`: o `Background.qml` do plugin
  per-monitor-background (MIT, © David Heinemeier Hansson e © 2026 John Holloway)
  no estado em que a migração foi preparada, antes da ponte Atelier. Foi
  reconstruído aplicando `packaging/background.patch` ao contrário sobre
  `packaging/Background.qml`. O sha256 bate com `before` em
  `packaging/migration-plan.json`. Os testes usam esta cópia em vez do plugin
  instalado, que muda com o tempo e já contém a ponte.
