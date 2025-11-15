import unittest
import os
import time
import logging

from sistema_bancario import (
    CuentaAhorro,
    CuentaCorriente,
    CuentaInversion,
    procesar_cuentas,
    LOGFILE,
)


def liberar_logfile():
    logger = logging.getLogger("sistema_bancario")
    for h in list(logger.handlers):
        try:
            logger.removeHandler(h)
            h.close()
        except:
            pass


def inicializar_logger():
    logger = logging.getLogger("sistema_bancario")
    if not logger.handlers:
        fh = logging.FileHandler(LOGFILE, encoding="utf-8")
        fh.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "%(asctime)s - %(levelname)s - %(message)s",
            "%Y-%m-%d %H:%M:%S"
        )
        fh.setFormatter(formatter)
        logger.addHandler(fh)


class TestSistemaBancario(unittest.TestCase):

    def setUp(self):
        # cerrar handlers antes de borrar archivo
        liberar_logfile()

        # borrar log
        if os.path.exists(LOGFILE):
            try:
                os.remove(LOGFILE)
            except:
                time.sleep(0.1)
                os.remove(LOGFILE)

        # volver a habilitar el logger
        inicializar_logger()

        # crear cuentas
        self.ahorro = CuentaAhorro("001", "Ana", saldo=1_000_000)
        self.corriente = CuentaCorriente(
            "002", "Beto",
            saldo=0.0,
            limite_sobregiro=50_000,
            comision_mantenimiento=2000.0
        )
        self.inversion = CuentaInversion(
            "003", "Carlos",
            saldo=5_000_000,
            portafolio={"AAPL": 2_000_000, "TSLA": 1_000_000},
            tasas_anuales={"AAPL": 0.085, "TSLA": 0.12}
        )

    def tearDown(self):
        liberar_logfile()

    def test_operaciones_basicas_y_transferencias(self):
        self.ahorro.depositar(20_000)
        self.assertAlmostEqual(self.ahorro.saldo, 1_020_000.0)

        self.corriente.depositar(100_000)
        self.corriente.retirar(120_000)
        self.assertTrue(self.corriente.saldo < 0)

        # transferencia
        self.ahorro + (self.corriente, 20_000)

        self.assertAlmostEqual(self.ahorro.saldo, 1_000_000.0)
        self.assertAlmostEqual(self.corriente.saldo, 0.0)  # ← corregido

    def test_procesar_cuentas_y_comparacion(self):
        cuentas = [self.ahorro, self.corriente, self.inversion]
        procesar_cuentas(cuentas)
        self.assertGreater(
            self.inversion.saldo,
            5_000_000 - sum(self.inversion.portafolio.values())
        )
        self.assertTrue(self.inversion > self.ahorro or self.ahorro > self.inversion)

    def test_log_generado(self):
        self.ahorro.depositar(1000)
        self.ahorro.retirar(500)
        self.ahorro + (self.corriente, 200)
        self.inversion.invertir("MSFT", 100_000, tasa_anual=0.06)
        procesar_cuentas([self.ahorro, self.corriente, self.inversion])

        time.sleep(0.1)

        self.assertTrue(os.path.exists(LOGFILE))

        with open(LOGFILE, "r", encoding="utf-8") as f:
            lines = [l for l in f.readlines() if l.strip()]

        self.assertGreaterEqual(len(lines), 10)


if __name__ == "__main__":
    unittest.main()
