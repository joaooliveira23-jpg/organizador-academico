"""Estudos em Grupo (fase 2: servidor, conta e perfil).

Regras do módulo:
- O SQLite continua sendo a fonte da verdade; este pacote nunca grava nas tabelas dos outros módulos.
- Nada daqui é importado enquanto o módulo está desligado: `config.py` só usa a biblioteca padrão, e o cliente HTTP
  (httpx) e o cofre (keyring) só são carregados quando a conta é usada.
- O app só conhece a URL do projeto e a chave PÚBLICA; a chave administrativa nunca entra no app."""
