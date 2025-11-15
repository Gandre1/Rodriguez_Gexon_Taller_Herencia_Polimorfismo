
# Sistema Bancario — Taller Herencia y Polimorfismo

## Qué incluye
- `sistema_bancario.py` — implementación completa.
- `test_sistema.py` — pruebas unitarias que generan el `transacciones.log`.
- `transacciones.log` — (se genera al ejecutar el sistema/test).
- `capturas/` — carpeta con capturas solicitadas.

## Requisitos
- Python 3.8+
- Módulos estándar: `datetime`, `abc`, `typing`, `logging`, `unittest`.

## Cómo ejecutar (local)
1. Guardar `sistema_bancario.py` y `test_sistema.py` en la misma carpeta.
2. Para probar manualmente:
   bash
   python sistema_bancario.py


* Aparecerá un menú interactivo para crear cuentas, depositar, retirar, transferir y procesar periodos.

3. Para ejecutar tests (genera `transacciones.log` con >10 transacciones):

   bash
   python test_sistema.py
   

## Formato de logs

* Archivo: `transacciones.log`
* Cada entrada: `YYYY-MM-DD HH:MM:SS - LEVEL - <TIPO> - detalle...`
