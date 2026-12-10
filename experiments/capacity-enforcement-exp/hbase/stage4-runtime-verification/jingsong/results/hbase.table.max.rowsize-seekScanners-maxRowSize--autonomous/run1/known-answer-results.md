| analyzer | known-answer input | expected | actual | match |
|---|---|---|---|---|
| unit | real instcheck (pass) | Confirmed | Confirmed | yes |
| unit | synthetic run-mode, all bands (pass, incl. next() arm) | Confirmed | Confirmed | yes |
| unit | alloc out of band (fail) | Not confirmed | Not confirmed | yes |
| unit | seek check not binding (refuted) | Refuted | Refuted | yes |
| unit | store file count != N (invalid) | Invalid | Invalid | yes |
| unit | NA / malformed readings | Not confirmed | Not confirmed | yes |
| unit | missing config (empty) | Invalid | Invalid | yes |
| cluster | real | Confirmed | Confirmed | yes |
| cluster | warn-in-seek-arm | Not confirmed | Not confirmed | yes |
| cluster | throw-arm-reads-all | Refuted | Refuted | yes |
| cluster | hfiles-changed | Invalid | Invalid | yes |
| cluster | missing-alloc | Not confirmed | Not confirmed | yes |
| cluster | control-did-not-run | Not confirmed | Not confirmed | yes |
| cluster | empty-alloc-snapshot | Not confirmed | Not confirmed | yes |
