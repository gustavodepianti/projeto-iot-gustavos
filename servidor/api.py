"""API REST do projeto: monitor de umidade do solo."""

from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query

from db import Banco

PASTA = Path(__file__).parent
load_dotenv(PASTA / ".env")

FUSO = ZoneInfo("America/Sao_Paulo")  # o banco guarda os horários neste fuso
LIMIAR_SECANDO = -0.5                 # queda mínima (pontos/hora) para "secando"

app = FastAPI(
    title="API - Monitor de umidade do solo",
    description="Dados do projeto CTIoT (ESP32 -> MQTT -> MySQL).",
    version="1.0",
)
banco = Banco()


def com_fuso(horario: datetime) -> datetime:
    """Acrescenta o fuso de Brasília a um horário lido do banco."""
    return horario.replace(tzinfo=FUSO)


def id_ou_404(nome: str) -> int:
    """Devolve o id do dispositivo ou responde 404 se ele não existir."""
    linhas = banco.consultar("SELECT id FROM dispositivos WHERE nome = %s", (nome,))
    if not linhas:
        raise HTTPException(status_code=404,
                            detail=f"Dispositivo '{nome}' nao encontrado")
    return linhas[0]["id"]


@app.get("/api/dispositivos")
def listar_dispositivos():
    """Lista os dispositivos cadastrados."""
    linhas = banco.consultar(
        "SELECT nome, projeto, criado_em FROM dispositivos ORDER BY nome")
    return [
        {"nome": l["nome"], "projeto": l["projeto"],
         "criado_em": com_fuso(l["criado_em"])}
        for l in linhas
    ]


@app.get("/api/dispositivos/{nome}/ultima")
def ultima_leitura(nome: str):
    """Última leitura de cada grandeza e há quantos segundos ela chegou (idade_s)."""
    dispositivo_id = id_ou_404(nome)
    linhas = banco.consultar(
        """
        SELECT grandeza, valor, recebido_em
        FROM leituras
        WHERE dispositivo_id = %s
          AND recebido_em = (SELECT MAX(recebido_em) FROM leituras
                             WHERE dispositivo_id = %s)
        ORDER BY grandeza
        """,
        (dispositivo_id, dispositivo_id),
    )
    if not linhas:
        return {"dispositivo": nome, "recebido_em": None,
                "idade_s": None, "leituras": []}

    recebido_em = linhas[0]["recebido_em"]
    idade_s = round((datetime.now() - recebido_em).total_seconds())
    return {
        "dispositivo": nome,
        "recebido_em": com_fuso(recebido_em),
        "idade_s": idade_s,
        "leituras": [
            {"grandeza": l["grandeza"], "valor": l["valor"],
             "recebido_em": com_fuso(l["recebido_em"])}
            for l in linhas
        ],
    }


@app.get("/api/dispositivos/{nome}/leituras")
def leituras_periodo(
    nome: str,
    grandeza: str = Query(..., max_length=30, description="Ex.: solo_pct"),
    horas: int = Query(24, ge=1, le=168, description="De 1 a 168 horas"),
):
    """Pares de horário e valor de uma grandeza nas últimas `horas` horas."""
    dispositivo_id = id_ou_404(nome)
    linhas = banco.consultar(
        """
        SELECT recebido_em, valor
        FROM leituras
        WHERE dispositivo_id = %s
          AND grandeza = %s
          AND recebido_em >= NOW() - INTERVAL %s HOUR
        ORDER BY recebido_em
        """,
        (dispositivo_id, grandeza, horas),
    )
    return [{"recebido_em": com_fuso(l["recebido_em"]), "valor": l["valor"]}
            for l in linhas]


@app.get("/api/dispositivos/{nome}/resumo")
def resumo(nome: str, horas: int = Query(24, ge=1, le=168)):
    """Mínimo, máximo, média e quantidade de cada grandeza no período."""
    dispositivo_id = id_ou_404(nome)
    return banco.consultar(
        """
        SELECT grandeza,
               COUNT(*)              AS quantidade,
               MIN(valor)            AS minimo,
               MAX(valor)            AS maximo,
               ROUND(AVG(valor), 1)  AS media
        FROM leituras
        WHERE dispositivo_id = %s
          AND recebido_em >= NOW() - INTERVAL %s HOUR
        GROUP BY grandeza
        ORDER BY grandeza
        """,
        (dispositivo_id, horas),
    )


@app.get("/api/dispositivos/{nome}/secagem")
def secagem(nome: str,
            grandeza: Literal["solo_pct", "solo_pct_b"] = "solo_pct"):
    """Compara a média da última hora com a da hora anterior: 1 = secando, 0 = estável."""
    dispositivo_id = id_ou_404(nome)
    linha = banco.consultar(
        """
        SELECT AVG(CASE WHEN recebido_em >= NOW() - INTERVAL 1 HOUR
                        THEN valor END) AS media_ultima,
               AVG(CASE WHEN recebido_em <  NOW() - INTERVAL 1 HOUR
                        THEN valor END) AS media_anterior
        FROM leituras
        WHERE dispositivo_id = %s
          AND grandeza = %s
          AND recebido_em >= NOW() - INTERVAL 2 HOUR
        """,
        (dispositivo_id, grandeza),
    )[0]
    ultima, anterior = linha["media_ultima"], linha["media_anterior"]

    if ultima is None or anterior is None:
        return {"dispositivo": nome, "grandeza": grandeza, "secando": 0,
                "variacao": None, "media_ultima_hora": None,
                "media_hora_anterior": None, "dados_suficientes": False}

    variacao = ultima - anterior
    return {
        "dispositivo": nome,
        "grandeza": grandeza,
        "secando": 1 if variacao <= LIMIAR_SECANDO else 0,
        "variacao": round(variacao, 2),
        "media_ultima_hora": round(ultima, 1),
        "media_hora_anterior": round(anterior, 1),
        "dados_suficientes": True,
    }