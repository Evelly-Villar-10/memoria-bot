import re
import secrets
from datetime import datetime, timedelta

from django.utils import timezone

from django.db import transaction
from django.db.models import Count, Min, Q

from .bot import turno_bot
from .models import Jogador, Partida
from .regras import (
    Carta, formam_par, novo_estado, posicoes_livres, resolver_par, resultado,
)


class ErroJogo(Exception):
    """Jogada inválida (carta que não existe, partida acabada etc.)."""


# ---------- identificação pelo nome ----------

NOME_VALIDO = re.compile(r"^[\w][\w \-]{0,18}[\w]$|^[\w]$", re.UNICODE)


def entrar(nome):
    """Acha (ou cria) o jogador com esse nome. Não há senha: só o nome."""
    nome = " ".join((nome or "").split())   # tira espaços sobrando
    if not nome or len(nome) > 20 or not NOME_VALIDO.match(nome):
        raise ErroJogo(
            "Use de 1 a 20 letras, números, espaços ou hífen no nome."
        )
    jogador, _ = Jogador.objects.get_or_create(
        chave=nome.casefold(), defaults={"nome": nome}
    )
    return jogador


# ---------- partidas ----------

def criar_partida(sessao, dificuldade, jogador=None, modo="bot", jogador2=None):
    if dificuldade not in ("facil", "medio", "dificil"):
        dificuldade = "medio"
    if modo not in ("bot", "pvp"):
        modo = "bot"
    if modo == "pvp" and (jogador is None or jogador2 is None):
        raise ErroJogo("No modo pessoa contra pessoa, os dois jogadores precisam de nome.")
    if modo == "pvp" and jogador.pk == jogador2.pk:
        raise ErroJogo("Os dois jogadores precisam ter nomes diferentes.")
    return Partida.objects.create(
        sessao=sessao,
        jogador=jogador,
        jogador2=jogador2 if modo == "pvp" else None,
        modo=modo,
        dificuldade=dificuldade,
        estado=novo_estado(modo),
    )


def partida_em_andamento(sessao, jogador=None):
    """Retorna a partida ativa mais recente acessível a este jogador/navegador.

    Em partidas online, os dois participantes podem retomar a mesma partida,
    independentemente de qual deles criou a sala ou de qual sessão a criou.
    Partidas anônimas continuam vinculadas somente à sessão original.
    """
    partidas_da_sessao_sem_identidade = Q(
        sessao=sessao, jogador__isnull=True, jogador2__isnull=True
    )
    if jogador is not None:
        filtro = (
            Q(jogador=jogador)
            | Q(jogador2=jogador)
            | partidas_da_sessao_sem_identidade
        )
    else:
        filtro = partidas_da_sessao_sem_identidade

    return (
        Partida.objects.filter(filtro, status="jogando")
        .order_by("-criada_em", "-pk")
        .first()
    )

@transaction.atomic
def virar_carta(sessao, partida_id, pos):
    partida = Partida.objects.select_for_update().get(pk=partida_id, sessao=sessao)
    estado = partida.estado
    pvp = partida.modo == "pvp"
    vez = estado.get("vez", "jogador")

    # Validar (o servidor confere tudo, sem confiar no navegador)
    if partida.status != "jogando":
        raise ErroJogo("A partida já terminou.")
    if not isinstance(pos, int) or not 0 <= pos < len(estado["cartas"]):
        raise ErroJogo("Posição inválida.")
    if estado["dono"][pos] is not None:
        raise ErroJogo("Essa carta já formou um par.")
    if pos in estado["viradas"]:
        raise ErroJogo("Você já virou essa carta.")

    # Virar a carta
    eventos = []
    codigo = estado["cartas"][pos]
    estado["viradas"].append(pos)
    if not pvp:
        estado["memoria_bot"][str(pos)] = codigo
    eventos.append({"tipo": "virar", "pos": pos, "carta": codigo, "quem": vez})

    # Se foi a segunda carta, conferir o par
    if len(estado["viradas"]) == 2:
        a, b = estado["viradas"]
        estado["viradas"] = []
        if vez == "jogador" or pvp:
            estado["jogadas"] += 1

        carta_a = Carta.de_codigo(estado["cartas"][a])
        carta_b = Carta.de_codigo(estado["cartas"][b])

        if formam_par(carta_a, carta_b):
            resolver_par(estado, a, b, vez)
            eventos.append({"tipo": "par", "pos": [a, b], "dono": vez})
        elif pvp:
            eventos.append({"tipo": "erro", "pos": [a, b]})
            estado["vez"] = "bot" if vez == "jogador" else "jogador"
        else:
            eventos.append({"tipo": "erro", "pos": [a, b]})
            eventos += turno_bot(estado, partida.dificuldade)

    # Ver se acabou
    if not posicoes_livres(estado):
        partida.status = "fim"
        partida.resultado = resultado(estado)
        eventos.append({"tipo": "fim", "resultado": partida.resultado,
                        "placar": estado["placar"]})

    # Salvar (placar e jogadas vão também para as colunas, para o histórico)
    partida.pares_jogador = estado["placar"]["jogador"]
    partida.pares_bot = estado["placar"]["bot"]
    partida.jogadas = estado["jogadas"]
    partida.estado = estado
    partida.save()
    return eventos


# ---------- partidas online por código de sala ----------

def criar_sala_online(sessao, jogador):
    if jogador is None:
        raise ErroJogo("Entre com seu nome antes de criar uma sala.")
    for _ in range(20):
        codigo = secrets.token_hex(3).upper()
        if not Partida.objects.filter(codigo_sala=codigo).exists():
            return Partida.objects.create(
                sessao=sessao, jogador=jogador, modo="pvp",
                codigo_sala=codigo, status="aguardando",
                dificuldade="medio", estado=novo_estado("pvp"),
            )
    raise ErroJogo("Não foi possível criar o código. Tente novamente.")


@transaction.atomic
def entrar_sala_online(codigo, jogador):
    if jogador is None:
        raise ErroJogo("Entre com seu nome antes de entrar em uma sala.")
    try:
        partida = Partida.objects.select_for_update().get(
            codigo_sala=(codigo or "").strip().upper(), modo="pvp"
        )
    except Partida.DoesNotExist:
        raise ErroJogo("Sala não encontrada. Confira o código.")
    if partida.status != "aguardando" or partida.jogador2_id is not None:
        raise ErroJogo("Essa sala já está cheia ou a partida começou.")
    if partida.jogador_id == jogador.pk:
        raise ErroJogo("Outra pessoa precisa entrar usando outro nome.")
    partida.jogador2 = jogador
    partida.status = "jogando"
    partida.save(update_fields=["jogador2", "status"])
    return partida


@transaction.atomic
def atualizar_estado_sala(partida):
    """Mantém as duas cartas diferentes visíveis por tempo suficiente para ambos verem."""
    estado = partida.estado
    fechar_em = estado.get("fechar_em")
    if fechar_em and timezone.now() >= datetime.fromisoformat(fechar_em):
        estado["viradas"] = []
        estado.pop("fechar_em", None)
        partida.estado = estado
        partida.save(update_fields=["estado"])
    return partida


@transaction.atomic
def virar_carta_online(partida_id, jogador, pos):
    try:
        partida = Partida.objects.select_for_update().get(pk=partida_id, modo="pvp")
    except Partida.DoesNotExist:
        raise ErroJogo("Sala não encontrada.")
    if jogador is None or jogador.pk not in (partida.jogador_id, partida.jogador2_id):
        raise ErroJogo("Você não participa desta partida.")
    if partida.status != "jogando" or partida.jogador2_id is None:
        raise ErroJogo("Aguardando o segundo jogador.")
    lado = "jogador" if jogador.pk == partida.jogador_id else "bot"
    atualizar_estado_sala(partida)
    estado = partida.estado
    if estado.get("fechar_em"):
        raise ErroJogo("Aguarde as cartas serem recolhidas.")
    if estado.get("vez", "jogador") != lado:
        raise ErroJogo("Ainda não é sua vez.")
    if not isinstance(pos, int) or not 0 <= pos < len(estado["cartas"]):
        raise ErroJogo("Posição inválida.")
    if estado["dono"][pos] is not None or pos in estado["viradas"]:
        raise ErroJogo("Essa carta não está disponível.")
    eventos = []
    codigo = estado["cartas"][pos]
    estado["viradas"].append(pos)
    eventos.append({"tipo": "virar", "pos": pos, "carta": codigo, "quem": lado})
    if len(estado["viradas"]) == 2:
        a, b = estado["viradas"]
        estado["jogadas"] += 1
        ca, cb = Carta.de_codigo(estado["cartas"][a]), Carta.de_codigo(estado["cartas"][b])
        if formam_par(ca, cb):
            resolver_par(estado, a, b, lado)
            estado["viradas"] = []
            estado.pop("fechar_em", None)
            eventos.append({"tipo": "par", "pos": [a, b], "dono": lado})
        else:
            eventos.append({"tipo": "erro", "pos": [a, b]})
            estado["vez"] = "bot" if lado == "jogador" else "jogador"
            # O outro navegador consulta o estado a cada 1s. Mantemos as cartas
            # abertas por 2,5s para que ele consiga enxergar a segunda carta.
            estado["fechar_em"] = (timezone.now() + timedelta(milliseconds=2500)).isoformat()
    if not posicoes_livres(estado):
        partida.status = "fim"
        partida.resultado = resultado(estado)
        eventos.append({"tipo": "fim", "resultado": partida.resultado, "placar": estado["placar"]})
    partida.pares_jogador = estado["placar"]["jogador"]
    partida.pares_bot = estado["placar"]["bot"]
    partida.jogadas = estado["jogadas"]
    partida.estado = estado
    partida.save()
    return eventos, partida


# ---------- histórico, estatísticas e ranking ----------

def _partidas_do(sessao, jogador):
    """Partidas terminadas de um jogador com nome (se houver) ou deste navegador."""
    if jogador is not None:
        return Partida.objects.filter(
            Q(jogador=jogador) | Q(jogador2=jogador), status="fim"
        )
    return Partida.objects.filter(sessao=sessao, jogador__isnull=True, status="fim")


def _resultado_para(partida, jogador):
    """Resultado do ponto de vista de `jogador` (o 'resultado' salvo é do jogador 1)."""
    if jogador is not None and partida.jogador2_id == jogador.pk:
        return {"vitoria": "derrota", "derrota": "vitoria"}.get(
            partida.resultado, partida.resultado
        )
    return partida.resultado


def historico(sessao, limite=10, jogador=None):
    """Últimas partidas terminadas do jogador (ou deste navegador)."""
    return (
        _partidas_do(sessao, jogador)
        .select_related("jogador", "jogador2")
        .order_by("-criada_em", "-pk")[:limite]
    )


def estatisticas(sessao, jogador=None):
    """Totais de vitórias, derrotas, empates e o melhor jogo."""
    if jogador is None:
        return _partidas_do(sessao, None).aggregate(
            total=Count("id"),
            vitorias=Count("id", filter=Q(resultado="vitoria")),
            derrotas=Count("id", filter=Q(resultado="derrota")),
            empates=Count("id", filter=Q(resultado="empate")),
            melhor=Min("jogadas", filter=Q(resultado="vitoria")),
        )

    totais = {"total": 0, "vitorias": 0, "derrotas": 0, "empates": 0, "melhor": None}
    for partida in _partidas_do(sessao, jogador):
        res = _resultado_para(partida, jogador)
        totais["total"] += 1
        if res == "vitoria":
            totais["vitorias"] += 1
            if totais["melhor"] is None or partida.jogadas < totais["melhor"]:
                totais["melhor"] = partida.jogadas
        elif res == "derrota":
            totais["derrotas"] += 1
        else:
            totais["empates"] += 1
    return totais


def ranking(limite=10):
    """
    Ranking entre os jogadores com nome: 3 pontos por vitória, 1 por empate.
    Desempate: mais vitórias, depois menos jogadas no melhor jogo.
    """
    placar = {}

    def conta(jogador, res, jogadas):
        if jogador is None:
            return
        linha = placar.setdefault(jogador.pk, {
            "nome": jogador.nome, "partidas": 0, "vitorias": 0,
            "empates": 0, "pontos": 0, "melhor": None,
        })
        linha["partidas"] += 1
        if res == "vitoria":
            linha["vitorias"] += 1
            linha["pontos"] += 3
            if linha["melhor"] is None or jogadas < linha["melhor"]:
                linha["melhor"] = jogadas
        elif res == "empate":
            linha["empates"] += 1
            linha["pontos"] += 1

    partidas = (
        Partida.objects.filter(status="fim")
        .filter(Q(jogador__isnull=False) | Q(jogador2__isnull=False))
        .select_related("jogador", "jogador2")
    )
    for p in partidas:
        conta(p.jogador, _resultado_para(p, p.jogador), p.jogadas)
        conta(p.jogador2, _resultado_para(p, p.jogador2), p.jogadas)

    linhas = sorted(
        placar.values(),
        key=lambda l: (-l["pontos"], -l["vitorias"],
                       l["melhor"] if l["melhor"] is not None else 999),
    )[:limite]
    for posicao, linha in enumerate(linhas, start=1):
        linha["posicao"] = posicao
    return linhas
