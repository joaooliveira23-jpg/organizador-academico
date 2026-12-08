class Repo:
    tabela = ""
    colunas: tuple = ()

    def __init__(self, conn):
        self.c = conn

    def criar(self, **d) -> int:
        cols = [k for k in d if k in self.colunas]
        cur = self.c.execute(f"INSERT INTO {self.tabela}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                             [d[k] for k in cols])
        self.c.commit()
        return cur.lastrowid

    def atualizar(self, id, **d) -> None:
        cols = [k for k in d if k in self.colunas]
        if cols:
            self.c.execute(f"UPDATE {self.tabela} SET {','.join(k + '=?' for k in cols)} WHERE id=?",
                           [d[k] for k in cols] + [id])
            self.c.commit()

    def obter(self, id):
        r = self.c.execute(f"SELECT * FROM {self.tabela} WHERE id=?", (id,)).fetchone()
        return dict(r) if r else None

    def excluir(self, id) -> None:
        self.c.execute(f"DELETE FROM {self.tabela} WHERE id=?", (id,))
        self.c.commit()
