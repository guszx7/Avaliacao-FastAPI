from datetime import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

app = FastAPI(
    title="API de Fila de Atendimento",
    description="API para gerenciamento de uma fila de atendimento presencial.",
    version="1.0.0",
)


class ClienteEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=20, description="Nome do cliente (até 20 caracteres)")
    tipo_atendimento: Literal["N", "P"] = Field(
        description="Tipo de atendimento: N para normal ou P para prioritário"
    )

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, valor: str) -> str:
        nome = valor.strip()
        if not nome:
            raise ValueError("O nome do cliente é obrigatório.")
        return nome


class ClienteResposta(BaseModel):
    posicao: int
    nome: str
    data_chegada: datetime


class ClienteCriado(ClienteResposta):
    tipo_atendimento: Literal["N", "P"]
    atendido: bool


# Os dados ficam em memória durante a execução da aplicação.
clientes: list[dict] = []


def clientes_pendentes() -> list[dict]:
    return [cliente for cliente in clientes if not cliente["atendido"]]


def atualizar_posicoes() -> None:
    pendentes = clientes_pendentes()
    prioritarios = [c for c in pendentes if c["tipo_atendimento"] == "P"]
    normais = [c for c in pendentes if c["tipo_atendimento"] == "N"]

    # A separação mantém a ordem de chegada dentro de cada tipo de atendimento.
    fila_ordenada = prioritarios + normais

    for posicao, cliente in enumerate(fila_ordenada, start=1):
        cliente["posicao"] = posicao


def listar_fila() -> list[dict]:
    pendentes = sorted(clientes_pendentes(), key=lambda cliente: cliente["posicao"])
    return [
        {
            "posicao": cliente["posicao"],
            "nome": cliente["nome"],
            "data_chegada": cliente["data_chegada"],
        }
        for cliente in pendentes
    ]


@app.get("/fila", response_model=list[ClienteResposta], summary="Listar clientes aguardando")
def get_fila():
    return listar_fila()


@app.get("/fila/{id}", response_model=ClienteResposta, summary="Consultar posição da fila")
def get_cliente(id: int):
    for cliente in clientes_pendentes():
        if cliente["posicao"] == id:
            return {
                "posicao": cliente["posicao"],
                "nome": cliente["nome"],
                "data_chegada": cliente["data_chegada"],
            }

    raise HTTPException(
        status_code=404,
        detail=f"Não existe cliente aguardando na posição {id}.",
    )


@app.post(
    "/fila",
    response_model=ClienteCriado,
    status_code=201,
    summary="Adicionar cliente à fila",
)
def post_fila(dados: ClienteEntrada):
    cliente = {
        "posicao": 0,
        "nome": dados.nome,
        "data_chegada": datetime.now().astimezone(),
        "tipo_atendimento": dados.tipo_atendimento,
        "atendido": False,
    }

    clientes.append(cliente)
    atualizar_posicoes()
    return cliente


@app.put("/fila", summary="Avançar a fila de atendimento")
def put_fila():
    pendentes = sorted(clientes_pendentes(), key=lambda cliente: cliente["posicao"])

    if not pendentes:
        return {
            "mensagem": "Não há clientes aguardando atendimento.",
            "cliente_atendido": None,
            "fila": [],
        }

    cliente_atendido = pendentes[0]
    cliente_atendido["posicao"] = 0
    cliente_atendido["atendido"] = True

    atualizar_posicoes()

    return {
        "mensagem": f"Cliente {cliente_atendido['nome']} encaminhado para atendimento.",
        "cliente_atendido": {
            "posicao": cliente_atendido["posicao"],
            "nome": cliente_atendido["nome"],
            "data_chegada": cliente_atendido["data_chegada"],
            "tipo_atendimento": cliente_atendido["tipo_atendimento"],
            "atendido": cliente_atendido["atendido"],
        },
        "fila": listar_fila(),
    }


@app.delete("/fila/{id}", summary="Remover cliente da fila")
def delete_fila(id: int):
    cliente_removido = None

    for cliente in clientes_pendentes():
        if cliente["posicao"] == id:
            cliente_removido = cliente
            break

    if cliente_removido is None:
        raise HTTPException(
            status_code=404,
            detail=f"Não existe cliente aguardando na posição {id}.",
        )

    clientes.remove(cliente_removido)
    atualizar_posicoes()

    return {
        "mensagem": f"Cliente {cliente_removido['nome']} removido da fila.",
        "fila": listar_fila(),
    }
