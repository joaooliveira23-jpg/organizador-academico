"""Roda uma função numa thread do QThreadPool e entrega o resultado (ou o erro) de volta na thread da interface.

Uso: `executar(lambda: conta.entrar(email, senha), ao_terminar, ao_falhar)`. A janela nunca trava esperando a rede;
os retornos chegam por sinal com conexão enfileirada, então podem mexer em widgets com segurança."""
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot

_vivos = set()  # mantém as pontes vivas até o retorno chegar


class _Ponte(QObject):
    _ok = Signal(object)
    _erro = Signal(object)

    def __init__(self, ok, erro):
        super().__init__()  # criada na thread da interface: os slots rodam nela
        self.cb_ok, self.cb_erro = ok, erro
        self._ok.connect(self._entrega_ok, Qt.ConnectionType.QueuedConnection)
        self._erro.connect(self._entrega_erro, Qt.ConnectionType.QueuedConnection)

    @Slot(object)
    def _entrega_ok(self, r):
        _vivos.discard(self)
        if self.cb_ok:
            self.cb_ok(r)

    @Slot(object)
    def _entrega_erro(self, e):
        _vivos.discard(self)
        if self.cb_erro:
            self.cb_erro(e)


class _Tarefa(QRunnable):
    def __init__(self, fn, ponte):
        super().__init__()
        self.fn, self.ponte = fn, ponte

    def run(self):
        try:
            r = self.fn()
        except Exception as e:  # noqa: BLE001 — qualquer falha volta para a interface decidir a mensagem
            self.ponte._erro.emit(e)
        else:
            self.ponte._ok.emit(r)


def executar(fn, ok=None, erro=None):
    ponte = _Ponte(ok, erro)
    _vivos.add(ponte)
    QThreadPool.globalInstance().start(_Tarefa(fn, ponte))
    return ponte
