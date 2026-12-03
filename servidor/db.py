"""Acesso ao banco MySQL (usado pelo coletor e, na semana 4, pela API)."""

import os
from datetime import datetime

import mysql.connector


class Banco:
    """Mantém uma conexão com o MySQL e reconecta sozinho se ela cair."""

    def __init__(self):
        self.config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORTA", "3306")),
            "user": os.getenv("DB_USUARIO"),
            "password": os.getenv("DB_SENHA"),
            "database": os.getenv("DB_NOME", "ctiot"),
        }
        self.conexao = None
        self.ids_dispositivos = {}  # cache: nome do dispositivo -> id no banco

    def _conexao(self):
        """Devolve uma conexão ativa, abrindo uma nova se for preciso."""
        if self.conexao is None or not self.conexao.is_connected():
            self.conexao = mysql.connector.connect(**self.config)
        return self.conexao

    def id_do_dispositivo(self, nome: str, projeto: str) -> int:
        """Devolve o id do dispositivo, cadastrando-o na primeira vez."""
        if nome in self.ids_dispositivos:
            return self.ids_dispositivos[nome]

        conexao = self._conexao()
        cursor = conexao.cursor()
        try:
            cursor.execute("SELECT id FROM dispositivos WHERE nome = %s", (nome,))
            linha = cursor.fetchone()
            if linha:
                id_dispositivo = linha[0]
            else:
                cursor.execute(
                    "INSERT INTO dispositivos (nome, projeto) VALUES (%s, %s)",
                    (nome, projeto),
                )
                conexao.commit()
                id_dispositivo = cursor.lastrowid
        finally:
            cursor.close()

        self.ids_dispositivos[nome] = id_dispositivo
        return id_dispositivo

    def gravar_leituras(self, nome: str, projeto: str, leituras: dict,
                        recebido_em: datetime) -> int:
        """Grava uma linha por grandeza. Devolve quantas linhas gravou."""
        dispositivo_id = self.id_do_dispositivo(nome, projeto)
        linhas = [
            (dispositivo_id, grandeza, float(valor), recebido_em)
            for grandeza, valor in leituras.items()
        ]

        conexao = self._conexao()
        cursor = conexao.cursor()
        try:
            cursor.executemany(
                "INSERT INTO leituras (dispositivo_id, grandeza, valor, recebido_em) "
                "VALUES (%s, %s, %s, %s)",
                linhas,
            )
            conexao.commit()
        except mysql.connector.Error:
            conexao.rollback()
            raise
        finally:
            cursor.close()
        return len(linhas)

            def consultar(self, sql: str, parametros: tuple = ()) -> list[dict]:
        """Executa um SELECT numa conexão própria e devolve as linhas como dicionários.

        Usado pela API: cada requisição abre e fecha a sua conexão, o que é
        seguro quando várias requisições chegam ao mesmo tempo.
        """
        conexao = mysql.connector.connect(**self.config)
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute(sql, parametros)
            linhas = cursor.fetchall()
            cursor.close()
            return linhas
        finally:
            conexao.close()