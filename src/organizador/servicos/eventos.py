class Eventos:
    """Barramento simples de eventos entre serviços e telas (ex.: 'tarefa_alterada', 'sessao_alterada').
    `versao` aumenta a cada evento: uma tela só precisa recarregar se a versão mudou desde a última atualização."""

    def __init__(self):
        self._ouvintes, self.versao = {}, 0

    def ouvir(self, evento, fn):
        self._ouvintes.setdefault(evento, []).append(fn)

    def emitir(self, evento, **dados):
        self.versao += 1
        for fn in list(self._ouvintes.get(evento, [])):
            fn(evento, dados)
