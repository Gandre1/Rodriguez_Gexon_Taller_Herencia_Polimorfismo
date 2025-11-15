from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import logging
import os

# ---------------------
# Configuración de logs
# ---------------------
LOGFILE = "transacciones.log"

logger = logging.getLogger("sistema_bancario")
logger.setLevel(logging.INFO)
# evitar añadir múltiples handlers si se ejecuta varias veces en el mismo intérprete
if not logger.handlers:
    fh = logging.FileHandler(LOGFILE, encoding="utf-8")
    fh.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s", "%Y-%m-%d %H:%M:%S")
    fh.setFormatter(formatter)
    logger.addHandler(fh)


def log_event(tipo: str, detalle: str) -> None:
    msg = f"{tipo} - {detalle}"
    logger.info(msg)


# ---------------------
# Clase abstracta base
# ---------------------
class CuentaBancaria(ABC):
    """
    Clase abstracta que define la interfaz básica de una cuenta bancaria.
    """

    def __init__(self, numero: str, titular: str, saldo: float = 0.0):
        self.numero = numero
        self.titular = titular
        self.saldo = float(saldo)

    @abstractmethod
    def calcular_interes(self) -> float:
        """
        Calcular interés (o rendimiento) para un periodo (se asume mensual).
        Debe retornar la cantidad de interés a acreditarse SIN modificar el saldo.
        """
        raise NotImplementedError

    @abstractmethod
    def aplicar_comision(self) -> float:
        """
        Calcular comisión a aplicar en el periodo (si aplica).
        Debe retornar la cantidad de comisión a descontar SIN modificar el saldo.
        """
        raise NotImplementedError

    def depositar(self, cantidad: float) -> None:
        if cantidad <= 0:
            raise ValueError("La cantidad a depositar debe ser positiva.")
        self.saldo += cantidad
        log_event("DEPÓSITO", f"{self.numero} | +{cantidad:,.2f} | Saldo: {self.saldo:,.2f}")

    def puede_retirar(self, cantidad: float) -> bool:
        """Comportamiento por defecto: no permitir saldo negativo."""
        return cantidad <= self.saldo

    def retirar(self, cantidad: float) -> None:
        if cantidad <= 0:
            raise ValueError("La cantidad a retirar debe ser positiva.")
        if not self.puede_retirar(cantidad):
            raise ValueError("Fondos insuficientes.")
        self.saldo -= cantidad
        log_event("RETIRO", f"{self.numero} | -{cantidad:,.2f} | Saldo: {self.saldo:,.2f}")

    def transferir_a(self, destino: "CuentaBancaria", cantidad: float) -> None:
        """
        Transferencia entre cuentas. Valida fondos según el tipo de cuenta origen.
        Registra ambas operaciones en el log.
        """
        if cantidad <= 0:
            raise ValueError("La cantidad a transferir debe ser positiva.")
        if not self.puede_retirar(cantidad):
            raise ValueError("Fondos insuficientes para transferir.")
        # retirar del origen
        self.saldo -= cantidad
        log_event("TRANSFERENCIA-SALIDA", f"{self.numero} -> {destino.numero} | -{cantidad:,.2f} | SaldoOrigen: {self.saldo:,.2f}")
        # depositar en destino
        destino.saldo += cantidad
        log_event("TRANSFERENCIA-ENTRADA", f"{self.numero} -> {destino.numero} | +{cantidad:,.2f} | SaldoDestino: {destino.saldo:,.2f}")

    # Sobrecarga de operador > para comparar saldos
    def __gt__(self, other: "CuentaBancaria") -> bool:
        if not isinstance(other, CuentaBancaria):
            return NotImplemented
        return self.saldo > other.saldo

    # Sobrecarga de operador + para realizar transferencias:
    # uso: cuenta_origen + (cuenta_destino, cantidad)
    def __add__(self, other):
        # caso transferencia: (destino, cantidad)
        if isinstance(other, tuple) and len(other) == 2:
            destino, cantidad = other
            if not isinstance(destino, CuentaBancaria):
                raise TypeError("El primer elemento del tuple debe ser una CuentaBancaria destino.")
            if not isinstance(cantidad, (int, float)):
                raise TypeError("La cantidad debe ser numérica.")
            self.transferir_a(destino, float(cantidad))
            return destino  # devolvemos el destino por conveniencia
        return NotImplemented

    def __str__(self) -> str:
        tipo = self.__class__.__name__
        return f"{tipo}-{self.numero}: Titular: {self.titular} | Saldo: ${self.saldo:,.2f}"

    def procesar_periodo(self) -> None:
        """
        Método de conveniencia que aplica interés y comisiones (si corresponde).
        Registra eventos en el log.
        """
        interes = self.calcular_interes()
        if intereses_valid := (interes != 0):
            self.saldo += interes
            log_event("INTERES", f"{self.numero} | +{interes:,.2f} | Saldo: {self.saldo:,.2f}")

        comision = self.aplicar_comision()
        if comision_valid := (comision != 0):
            # comisiones se restan
            self.saldo -= comision
            log_event("COMISION", f"{self.numero} | -{comision:,.2f} | Saldo: {self.saldo:,.2f}")


# ---------------------
# Implementaciones
# ---------------------
class CuentaAhorro(CuentaBancaria):
    """
    Cuenta de ahorro: interés anual fijo (2% por defecto) aplicado mensualmente.
    No comisiones mensuales por mantenimiento.
    """

    def __init__(self, numero: str, titular: str, saldo: float = 0.0, tasa_anual: float = 0.02):
        super().__init__(numero, titular, saldo)
        self.tasa_anual = float(tasa_anual)

    def calcular_interes(self) -> float:
        # interés mensual
        interes = self.saldo * (self.tasa_anual / 12.0)
        return round(interes, 2)

    def aplicar_comision(self) -> float:
        return 0.0  # sin comisión mensual


class CuentaCorriente(CuentaBancaria):
    """
    Cuenta corriente con límite de sobregiro y comisión por mantenimiento mensual.
    """

    def __init__(self, numero: str, titular: str, saldo: float = 0.0,
                 limite_sobregiro: float = 0.0, comision_mantenimiento: float = 5000.0):
        super().__init__(numero, titular, saldo)
        self.limite_sobregiro = float(limite_sobregiro)  # cantidad permitida a deber (positiva)
        self.comision_mantenimiento = float(comision_mantenimiento)

    def puede_retirar(self, cantidad: float) -> bool:
        # permite que saldo llegue hasta -limite_sobregiro
        return (self.saldo - cantidad) >= -self.limite_sobregiro

    def calcular_interes(self) -> float:
        # normalmente cuenta corriente no paga intereses: 0
        return 0.0

    def aplicar_comision(self) -> float:
        # se aplica comision_mantenimiento si la cuenta existe (puede ajustarse)
        return round(self.comision_mantenimiento, 2)

    def __str__(self) -> str:
        base = super().__str__()
        return f"{base} | Límite sobregiro: ${self.limite_sobregiro:,.2f}"


class CuentaInversion(CuentaBancaria):
    """
    Cuenta de inversión que contiene un portafolio (dict ticker -> monto invertido)
    y calcula rendimientos según tasas anuales por ticker.
    """

    def __init__(self, numero: str, titular: str, saldo: float = 0.0,
                 portafolio: Optional[Dict[str, float]] = None,
                 tasas_anuales: Optional[Dict[str, float]] = None):
        super().__init__(numero, titular, saldo)
        # portafolio: dinero invertido por ticker (valores en la misma moneda que saldo)
        self.portafolio = portafolio.copy() if portafolio else {}
        # tasas anuales por ticker (ej: {"AAPL": 0.08, "TSLA": 0.12})
        self.tasas_anuales = tasas_anuales.copy() if tasas_anuales else {}

    def calcular_interes(self) -> float:
        # calculamos rendimiento mensual del portafolio
        total_rendimiento = 0.0
        for ticker, monto in self.portafolio.items():
            tasa = self.tasas_anuales.get(ticker, 0.0)
            rendimiento_mensual = monto * (tasa / 12.0)
            total_rendimiento += rendimiento_mensual
        # opcional: redondeo a 2 decimales para monedas
        return round(total_rendimiento, 2)

    def aplicar_comision(self) -> float:
        # supongamos que no hay comisión mensual sobre inversiones en este ejercicio
        return 0.0

    def invertir(self, ticker: str, monto: float, tasa_anual: float = 0.0) -> None:
        if monto <= 0:
            raise ValueError("Monto de inversión debe ser positivo.")
        # disminuir saldo disponible y aumentar portafolio
        if monto > self.saldo:
            raise ValueError("No hay saldo suficiente para invertir ese monto.")
        self.saldo -= monto
        self.portafolio[ticker] = self.portafolio.get(ticker, 0.0) + monto
        self.tasas_anuales[ticker] = tasa_anual
        log_event("INVERSION", f"{self.numero} | {ticker} +{monto:,.2f} | Saldo: {self.saldo:,.2f}")

    def retirar_inversion(self, ticker: str, monto: float) -> None:
        available = self.portafolio.get(ticker, 0.0)
        if monto <= 0 or monto > available:
            raise ValueError("Monto inválido o mayor que la inversión disponible.")
        self.portafolio[ticker] = available - monto
        self.saldo += monto
        log_event("RETIRO-INVERSION", f"{self.numero} | {ticker} -{monto:,.2f} | Saldo: {self.saldo:,.2f}")

    def __str__(self) -> str:
        base = super().__str__()
        port = ", ".join(f"{t}:{m:,.2f}" for t, m in self.portafolio.items()) or "vacío"
        return f"{base} | Portafolio: {port}"


# ---------------------
# Función polimórfica
# ---------------------
def procesar_cuentas(cuentas: List[CuentaBancaria]) -> None:
    """
    Aplica las operaciones mensuales a una lista mixta de cuentas:
    - Calcula y acredita intereses/rendimientos
    - Aplica comisiones
    - Registra todo en el log
    (Polimorfismo: cada subclase responde según su implementación)
    """
    log_event("PROCESO-MENSUAL", f"Iniciando proceso mensual para {len(cuentas)} cuentas")
    for c in cuentas:
        old_saldo = c.saldo
        c.procesar_periodo()
        log_event("PROCESO-DETALLE", f"{c.numero} | SaldoAntes: {old_saldo:,.2f} | SaldoDespues: {c.saldo:,.2f}")
    log_event("PROCESO-MENSUAL", "Fin del proceso mensual")


# ---------------------
# Menú interactivo simple
# ---------------------
def menu_interactivo():
    cuentas: Dict[str, CuentaBancaria] = {}

    def crear_cuenta():
        tipo = input("Tipo (ahorro/corriente/inversion): ").strip().lower()
        numero = input("Número de cuenta: ").strip()
        titular = input("Titular: ").strip()
        saldo = float(input("Saldo inicial: ") or 0.0)
        if tipo == "ahorro":
            cuenta = CuentaAhorro(numero, titular, saldo)
        elif tipo == "corriente":
            limite = float(input("Límite sobregiro: ") or 0.0)
            comision = float(input("Comisión mantenimiento mensual: ") or 5000.0)
            cuenta = CuentaCorriente(numero, titular, saldo, limite_sobregiro=limite, comision_mantenimiento=comision)
        elif tipo == "inversion":
            cuenta = CuentaInversion(numero, titular, saldo, portafolio={}, tasas_anuales={})
        else:
            print("Tipo desconocido.")
            return
        cuentas[numero] = cuenta
        print("Cuenta creada:", cuenta)
        log_event("CREAR-CUENTA", f"{numero} | Tipo: {tipo} | Titular: {titular} | Saldo: {saldo:,.2f}")

    def listar_cuentas():
        if not cuentas:
            print("No hay cuentas.")
            return
        print("Estado de Cuentas:")
        for c in cuentas.values():
            print(str(c))

    def oper_deposito():
        num = input("Cuenta destino (número): ").strip()
        if num not in cuentas:
            print("Cuenta no encontrada.")
            return
        cantidad = float(input("Cantidad a depositar: "))
        cuentas[num].depositar(cantidad)
        print("Depósito realizado.")

    def oper_retiro():
        num = input("Cuenta origen (número): ").strip()
        if num not in cuentas:
            print("Cuenta no encontrada.")
            return
        cantidad = float(input("Cantidad a retirar: "))
        try:
            cuentas[num].retirar(cantidad)
            print("Retiro realizado.")
        except Exception as e:
            print("Error:", e)

    def oper_transferencia():
        origen = input("Cuenta origen (número): ").strip()
        destino = input("Cuenta destino (número): ").strip()
        if origen not in cuentas or destino not in cuentas:
            print("Cuenta origen o destino no encontrada.")
            return
        cantidad = float(input("Cantidad a transferir: "))
        try:
            # uso de la sobrecarga + : cuentas[origen] + (cuentas[destino], cantidad)
            cuentas[origen] + (cuentas[destino], cantidad)
            print("Transferencia realizada.")
        except Exception as e:
            print("Error:", e)

    def oper_procesar():
        procesar_cuentas(list(cuentas.values()))
        print("Proceso mensual aplicado a todas las cuentas.")

    def comparar():
        a = input("Cuenta A (número): ").strip()
        b = input("Cuenta B (número): ").strip()
        if a not in cuentas or b not in cuentas:
            print("Cuentas inválidas.")
            return
        if cuentas[a] > cuentas[b]:
            print(f"{a} tiene mayor saldo que {b}")
        else:
            print(f"{b} tiene mayor o igual saldo que {a}")

    acciones = {
        "1": ("Crear cuenta", crear_cuenta),
        "2": ("Listar cuentas", listar_cuentas),
        "3": ("Depositar", oper_deposito),
        "4": ("Retirar", oper_retiro),
        "5": ("Transferir", oper_transferencia),
        "6": ("Procesar periodo (intereses/comisiones)", oper_procesar),
        "7": ("Comparar cuentas (operador >)", comparar),
        "0": ("Salir", None),
    }

    while True:
        print("\n--- MENÚ SISTEMA BANCARIO ---")
        for k, (desc, _) in acciones.items():
            print(f"{k}. {desc}")
        op = input("Elija opción: ").strip()
        if op == "0":
            print("Saliendo...")
            break
        entry = acciones.get(op)
        if not entry:
            print("Opción inválida.")
            continue
        _, fn = entry
        try:
            fn()
        except Exception as e:
            print("Error durante operación:", e)

if __name__ == "__main__":
    menu_interactivo()