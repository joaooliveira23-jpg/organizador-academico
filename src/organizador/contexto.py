from organizador.config.caminhos import caminho_db
from organizador.db.conexao import conectar
from organizador.db.repositorios.cadastros_repo import CategoriaRepo, DisciplinaRepo
from organizador.db.repositorios.tarefa_repo import TarefaRepo
from organizador.grupo.config import ConfigGrupo
from organizador.servicos.cadastro_servico import CadastroServico
from organizador.servicos.calendario_servico import CalendarioServico
from organizador.servicos.estatisticas_servico import EstatisticasServico
from organizador.servicos.eventos import Eventos
from organizador.servicos.foco_servico import FocoServico
from organizador.servicos.inicio_servico import InicioServico
from organizador.servicos.semana_servico import SemanaServico
from organizador.servicos.tarefa_servico import TarefaServico


class Contexto:
    """Agrupa conexão, repositórios e serviços; abrir() recria tudo (usado após restaurar backup)."""

    def __init__(self, caminho=None):
        self.caminho = caminho or caminho_db()
        self.eventos = Eventos()  # criado uma vez: as telas se registram nele e ele sobrevive ao abrir()
        self.abrir()

    def abrir(self):
        self.conn = conectar(self.caminho)
        self.tarefas = TarefaServico(TarefaRepo(self.conn), self.eventos)
        self.semana = SemanaServico(self.tarefas.r)
        self.disciplinas = DisciplinaRepo(self.conn)
        self.categorias = CategoriaRepo(self.conn)
        self.cadastros = CadastroServico(self.conn, self.disciplinas, self.categorias, self.eventos)
        self.inicio = InicioServico(self.tarefas, self.semana, self.disciplinas)
        self.foco = FocoServico(self.conn, self.tarefas.r, self.disciplinas, eventos=self.eventos)
        self.estatisticas = EstatisticasServico(self.conn, self.foco, self.disciplinas)
        self.calendario = CalendarioServico(self.conn, self.tarefas.r, self.disciplinas, eventos=self.eventos)
        self.foco.recuperar()  # sessão que ficou 'running' com o programa fechado vira 'pausada'
        self.grupo_config = ConfigGrupo(self.conn)  # só lê/grava a tabela configuracao; nada de rede
        self._conta_grupo = self._salas_grupo = None

    def conta_grupo(self):
        """Serviço de conta do Estudos em Grupo, criado na primeira vez que é pedido (carrega httpx/keyring só aí)."""
        if self._conta_grupo is None:
            from organizador.grupo.conta import ServicoConta
            self._conta_grupo = ServicoConta(self.grupo_config)
        return self._conta_grupo

    def salas_grupo(self):
        """Serviço de salas do Estudos em Grupo (usa a mesma conta)."""
        if self._salas_grupo is None or self._salas_grupo.conta is not self.conta_grupo():
            from organizador.grupo.salas import ServicoSalas
            self._salas_grupo = ServicoSalas(self.conta_grupo())
        return self._salas_grupo

    def fechar(self):
        self.conn.close()
