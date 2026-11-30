import json

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .models import Jogador, Partida
from .servicos import (
    ErroJogo,
    criar_partida,
    entrar,
    estatisticas,
    historico,
    partida_em_andamento,
    ranking,
    virar_carta,
    criar_sala_online, entrar_sala_online, virar_carta_online, atualizar_estado_sala,
)

@ensure_csrf_cookie
def lobby(request):
    sessao = obter_sessao(request)
    jogador = obter_jogador(request)
    return render(request, "jogo/lobby.html", {
        "jogador": jogador,
        "estatisticas": estatisticas(sessao, jogador),
        "historico": historico(sessao, jogador=jogador),
        "ranking": ranking(),
        "em_andamento": partida_em_andamento(sessao, jogador),
    })


def obter_dados(request):
    """Lê os dados enviados pelo navegador."""
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    return request.POST


def obter_sessao(request):
    """Garante que este navegador tenha uma sessão."""
    if request.session.session_key is None:
        request.session.create()

    return request.session.session_key


def obter_jogador(request):
    """O jogador que 'entrou' com um nome neste navegador (ou None)."""
    jogador_id = request.session.get("jogador_id")
    if jogador_id is None:
        return None
    return Jogador.objects.filter(pk=jogador_id).first()


def nomes_da_partida(partida):
    """Nomes exibidos para as duas vagas ("jogador" e "bot")."""
    if partida.modo == "pvp":
        return {
            "jogador": partida.jogador.nome if partida.jogador else "Jogador 1",
            "bot": partida.jogador2.nome if partida.jogador2 else "Jogador 2",
        }
    return {
        "jogador": partida.jogador.nome if partida.jogador else "Você",
        "bot": "Bot",
    }


def estado_publico(partida):
    """
    Devolve o estado do jogo sem revelar as cartas escondidas.
    """
    estado = partida.estado
    cartas_visiveis = []

    for pos, codigo in enumerate(estado["cartas"]):
        if (
            estado["dono"][pos] is not None
            or pos in estado["viradas"]
        ):
            cartas_visiveis.append(codigo)
        else:
            cartas_visiveis.append(None)

    return {
        "id": partida.pk,
        "codigo_sala": partida.codigo_sala,
        "modo": partida.modo,
        "nomes": nomes_da_partida(partida),
        "vez": estado.get("vez", "jogador"),
        "dificuldade": partida.dificuldade,
        "status": partida.status,
        "resultado": partida.resultado,
        "cartas": cartas_visiveis,
        "dono": estado["dono"],
        "viradas": estado["viradas"],
        "placar": estado["placar"],
        "jogadas": estado["jogadas"],
    }


@require_POST
def criar_partida_view(request):
    dados = obter_dados(request)

    if dados is None:
        return JsonResponse(
            {"erro": "O corpo da requisição não contém JSON válido."},
            status=400,
        )

    dificuldade = dados.get("dificuldade", "medio")
    modo = dados.get("modo", "bot")

    sessao = obter_sessao(request)
    jogador = obter_jogador(request)
    jogador2 = None

    try:
        if modo == "pvp":
            if jogador is None:
                raise ErroJogo("Entre com o seu nome antes de jogar a dois.")
            jogador2 = entrar(dados.get("nome2"))

        partida = criar_partida(
            sessao, dificuldade, jogador=jogador, modo=modo, jogador2=jogador2,
        )
    except ErroJogo as erro:
        return JsonResponse({"erro": str(erro)}, status=400)

    return JsonResponse(
        {
            "mensagem": "Partida criada com sucesso.",
            "partida": estado_publico(partida),
        },
        status=201,
    )


@require_POST
def entrar_view(request):
    """Identificação simples: só o nome, sem senha."""
    dados = obter_dados(request)

    if dados is None:
        return JsonResponse(
            {"erro": "O corpo da requisição não contém JSON válido."},
            status=400,
        )

    obter_sessao(request)
    try:
        jogador = entrar(dados.get("nome"))
    except ErroJogo as erro:
        return JsonResponse({"erro": str(erro)}, status=400)

    request.session["jogador_id"] = jogador.pk
    return JsonResponse({"jogador": {"id": jogador.pk, "nome": jogador.nome}})


@require_POST
def sair_view(request):
    request.session.pop("jogador_id", None)
    return JsonResponse({"mensagem": "Você saiu."})


@require_GET
def atual_view(request):
    """Devolve a partida salva (não terminada), para retomar de onde parou."""
    sessao = obter_sessao(request)
    jogador = obter_jogador(request)
    partida = partida_em_andamento(sessao, jogador)

    if partida is None:
        return JsonResponse({"erro": "Nenhuma partida em andamento."}, status=404)

    dados_partida = estado_publico(partida)

    if partida.modo == "pvp" and partida.codigo_sala:
        # A sala pertence aos dois participantes; não transfere a sessão do criador.
        if jogador is None or jogador.pk not in (partida.jogador_id, partida.jogador2_id):
            return JsonResponse({"erro": "Você não participa desta partida."}, status=403)
        dados_partida["meu_lado"] = (
            "jogador" if jogador.pk == partida.jogador_id else "bot"
        )
    else:
        # Partidas locais/contra o bot continuam vinculadas à sessão que retoma.
        if partida.sessao != sessao:
            partida.sessao = sessao
            partida.save(update_fields=["sessao"])

    return JsonResponse({"partida": dados_partida})

@require_POST
def virar_carta_view(request, partida_id):
    dados = obter_dados(request)

    if dados is None:
        return JsonResponse(
            {"erro": "O corpo da requisição não contém JSON válido."},
            status=400,
        )

    try:
        posicao = int(dados.get("posicao"))
    except (TypeError, ValueError):
        return JsonResponse(
            {"erro": "Informe uma posição válida."},
            status=400,
        )

    sessao = obter_sessao(request)

    try:
        eventos = virar_carta(sessao, partida_id, posicao)

        partida = Partida.objects.get(
            pk=partida_id,
            sessao=sessao,
        )

    except Partida.DoesNotExist:
        return JsonResponse(
            {"erro": "Partida não encontrada."},
            status=404,
        )

    except ErroJogo as erro:
        return JsonResponse(
            {"erro": str(erro)},
            status=400,
        )

    return JsonResponse(
        {
            "eventos": eventos,
            "partida": estado_publico(partida),
        }
    )


@require_GET
def estado_partida_view(request, partida_id):
    sessao = request.session.session_key

    if sessao is None:
        return JsonResponse(
            {"erro": "Partida não encontrada."},
            status=404,
        )

    try:
        partida = Partida.objects.get(
            pk=partida_id,
            sessao=sessao,
        )
    except Partida.DoesNotExist:
        return JsonResponse(
            {"erro": "Partida não encontrada."},
            status=404,
        )

    return JsonResponse(
        {"partida": estado_publico(partida)}
    )

def service_worker(request):
    """
    Service worker mínimo: deixa o site instalável como app (PWA).
    Precisa ser servido da raiz ("/") para valer para o site inteiro.
    """
    codigo = (
        "self.addEventListener('install', () => self.skipWaiting());\n"
        "self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));\n"
        "self.addEventListener('fetch', () => {});\n"
    )
    return HttpResponse(codigo, content_type="application/javascript")


@require_POST
def criar_sala_view(request):
    obter_sessao(request)
    try:
        partida = criar_sala_online(request.session.session_key, obter_jogador(request))
    except ErroJogo as erro:
        return JsonResponse({"erro": str(erro)}, status=400)
    return JsonResponse({"partida": estado_publico(partida)}, status=201)


@require_POST
def entrar_sala_view(request):
    dados = obter_dados(request)
    if dados is None:
        return JsonResponse({"erro": "JSON inválido."}, status=400)
    obter_sessao(request)
    try:
        partida = entrar_sala_online(dados.get("codigo"), obter_jogador(request))
    except ErroJogo as erro:
        return JsonResponse({"erro": str(erro)}, status=400)
    resposta = estado_publico(partida)
    resposta["meu_lado"] = "jogador" if request.session.get("jogador_id") == partida.jogador_id else "bot"
    return JsonResponse({"partida": resposta})


@require_GET
def estado_sala_view(request, partida_id):
    jogador = obter_jogador(request)
    partida = Partida.objects.filter(pk=partida_id, modo="pvp").first()
    if partida is None or jogador is None or jogador.pk not in (partida.jogador_id, partida.jogador2_id):
        return JsonResponse({"erro": "Sala não encontrada."}, status=404)
    partida = atualizar_estado_sala(partida)
    dados = estado_publico(partida)
    dados["meu_lado"] = "jogador" if jogador.pk == partida.jogador_id else "bot"
    return JsonResponse({"partida": dados})


@require_POST
def virar_carta_sala_view(request, partida_id):
    dados = obter_dados(request)
    if dados is None:
        return JsonResponse({"erro": "JSON inválido."}, status=400)
    try:
        pos = int(dados.get("posicao"))
        eventos, partida = virar_carta_online(partida_id, obter_jogador(request), pos)
    except (TypeError, ValueError):
        return JsonResponse({"erro": "Informe uma posição válida."}, status=400)
    except ErroJogo as erro:
        return JsonResponse({"erro": str(erro)}, status=400)
    resposta = estado_publico(partida)
    jogador = obter_jogador(request)
    resposta["meu_lado"] = "jogador" if jogador.pk == partida.jogador_id else "bot"
    return JsonResponse({"eventos": eventos, "partida": resposta})
