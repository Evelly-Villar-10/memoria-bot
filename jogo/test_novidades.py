import json

from django.test import TestCase
from django.urls import reverse

from .bot import turno_bot
from .models import Jogador, Partida
from .regras import Carta, formam_par, novo_estado, posicoes_livres
from .servicos import (
    ErroJogo,
    criar_partida,
    entrar,
    estatisticas,
    historico,
    partida_em_andamento,
    ranking,
    virar_carta,
)


def posicoes_do_par(estado):
    """Acha duas posições que formam par."""
    cartas = [Carta.de_codigo(c) for c in estado["cartas"]]
    for i in range(len(cartas)):
        for j in range(i + 1, len(cartas)):
            if formam_par(cartas[i], cartas[j]):
                return i, j


def duas_posicoes_sem_par(estado):
    cartas = [Carta.de_codigo(c) for c in estado["cartas"]]
    for i in range(len(cartas)):
        for j in range(i + 1, len(cartas)):
            if not formam_par(cartas[i], cartas[j]):
                return i, j


class EntrarTest(TestCase):

    def test_cria_jogador_e_reaproveita_o_mesmo_nome(self):
        ana = entrar("Ana")
        de_novo = entrar("  ana ")

        self.assertEqual(ana.pk, de_novo.pk)
        self.assertEqual(Jogador.objects.count(), 1)
        self.assertEqual(ana.nome, "Ana")

    def test_nome_invalido(self):
        for nome in ["", "   ", "a" * 21, "<script>", None]:
            with self.assertRaises(ErroJogo):
                entrar(nome)


class PvpTest(TestCase):

    def setUp(self):
        self.ana = entrar("Ana")
        self.beto = entrar("Beto")
        self.partida = criar_partida(
            "sessao-pvp", "medio", jogador=self.ana, modo="pvp", jogador2=self.beto
        )

    def recarregar(self):
        self.partida.refresh_from_db()
        return self.partida.estado

    def test_pvp_exige_dois_jogadores_diferentes(self):
        with self.assertRaises(ErroJogo):
            criar_partida("s", "medio", jogador=self.ana, modo="pvp")
        with self.assertRaises(ErroJogo):
            criar_partida("s", "medio", jogador=self.ana, modo="pvp", jogador2=self.ana)

    def test_erro_passa_a_vez_e_nao_chama_o_bot(self):
        a, b = duas_posicoes_sem_par(self.partida.estado)
        virar_carta("sessao-pvp", self.partida.pk, a)
        eventos = virar_carta("sessao-pvp", self.partida.pk, b)

        self.assertEqual([e["tipo"] for e in eventos], ["virar", "erro"])
        estado = self.recarregar()
        self.assertEqual(estado["vez"], "bot")   # "bot" = segunda pessoa
        self.assertEqual(estado["placar"], {"jogador": 0, "bot": 0})

        # Agora a carta virada é da segunda pessoa.
        eventos = virar_carta("sessao-pvp", self.partida.pk, a)
        self.assertEqual(eventos[0]["quem"], "bot")

    def test_acerto_mantem_a_vez_e_pontua_quem_jogou(self):
        a, b = posicoes_do_par(self.partida.estado)
        virar_carta("sessao-pvp", self.partida.pk, a)
        eventos = virar_carta("sessao-pvp", self.partida.pk, b)

        self.assertEqual(eventos[-1], {"tipo": "par", "pos": [a, b], "dono": "jogador"})
        estado = self.recarregar()
        self.assertEqual(estado["vez"], "jogador")
        self.assertEqual(estado["placar"]["jogador"], 1)

    def test_partida_termina_e_conta_para_os_dois_no_ranking(self):
        # Joga a partida inteira: a pessoa 1 acerta todos os pares.
        while self.recarregar() and self.partida.status == "jogando":
            estado = self.partida.estado
            livres = set(posicoes_livres(estado))
            cartas = [Carta.de_codigo(c) for c in estado["cartas"]]
            a = min(livres)
            b = next(j for j in livres if j != a and formam_par(cartas[a], cartas[j]))
            virar_carta("sessao-pvp", self.partida.pk, a)
            virar_carta("sessao-pvp", self.partida.pk, b)
        self.assertEqual(self.partida.resultado, "vitoria")

        tabela = {l["nome"]: l for l in ranking()}
        self.assertEqual(tabela["Ana"]["vitorias"], 1)
        self.assertEqual(tabela["Beto"]["vitorias"], 0)
        self.assertEqual(tabela["Ana"]["posicao"], 1)

        # Do ponto de vista do Beto, é uma derrota.
        self.assertEqual(estatisticas("x", self.beto)["derrotas"], 1)
        self.assertEqual(estatisticas("x", self.ana)["vitorias"], 1)
        self.assertEqual(len(list(historico("x", jogador=self.beto))), 1)


class BotMaisEspertoTest(TestCase):

    def test_segunda_carta_prefere_cartas_desconhecidas(self):
        # O bot conhece uma carta de cada par (nenhum par completo conhecido).
        # Ao errar, a 2ª carta virada nunca deve ser uma carta que ele já
        # conhecia (jogada perdida): ou forma par, ou é desconhecida.
        for _ in range(50):
            estado = novo_estado()
            cartas = [Carta.de_codigo(c) for c in estado["cartas"]]
            conhecidas = set()
            for i in range(len(cartas)):
                if not any(formam_par(cartas[i], cartas[j]) for j in conhecidas):
                    conhecidas.add(i)
            estado["memoria_bot"] = {str(i): estado["cartas"][i] for i in conhecidas}

            eventos = turno_bot(estado, "dificil", esquecimento=0)
            viradas = [e["pos"] for e in eventos if e["tipo"] == "virar"]

            a, b = viradas[0], viradas[1]
            self.assertTrue(
                b not in conhecidas or formam_par(cartas[a], cartas[b])
            )


class ViewsNovasTest(TestCase):

    def post(self, nome_url, dados, **kwargs):
        return self.client.post(
            reverse(nome_url, **kwargs),
            data=json.dumps(dados),
            content_type="application/json",
        )

    def test_entrar_e_sair(self):
        resposta = self.post("entrar", {"nome": "Carla"})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["jogador"]["nome"], "Carla")

        pagina = self.client.get(reverse("lobby"))
        self.assertContains(pagina, "Carla")

        self.post("sair", {})
        pagina = self.client.get(reverse("lobby"))
        self.assertNotContains(pagina, "Olá, <strong>Carla")

    def test_entrar_com_nome_invalido(self):
        resposta = self.post("entrar", {"nome": "<b>"})
        self.assertEqual(resposta.status_code, 400)

    def test_pvp_precisa_de_nome(self):
        resposta = self.post("criar_partida", {"modo": "pvp", "nome2": "Beto"})
        self.assertEqual(resposta.status_code, 400)

    def test_criar_partida_pvp(self):
        self.post("entrar", {"nome": "Ana"})
        resposta = self.post("criar_partida", {"modo": "pvp", "nome2": "Beto"})

        self.assertEqual(resposta.status_code, 201)
        partida = resposta.json()["partida"]
        self.assertEqual(partida["modo"], "pvp")
        self.assertEqual(partida["nomes"], {"jogador": "Ana", "bot": "Beto"})
        self.assertEqual(partida["vez"], "jogador")

    def test_pvp_com_mesmo_nome_e_recusado(self):
        self.post("entrar", {"nome": "Ana"})
        resposta = self.post("criar_partida", {"modo": "pvp", "nome2": "ana"})
        self.assertEqual(resposta.status_code, 400)

    def test_retomar_partida_salva_em_outro_navegador(self):
        self.post("entrar", {"nome": "Ana"})
        criada = self.post("criar_partida", {"modo": "bot", "dificuldade": "facil"}).json()
        partida_id = criada["partida"]["id"]
        self.post("virar_carta", {"posicao": 0}, kwargs={"partida_id": partida_id})

        # Outro navegador: entra com o mesmo nome e retoma.
        from django.test import Client
        outro = Client()
        outro.post(
            reverse("entrar"), data=json.dumps({"nome": "ana"}),
            content_type="application/json",
        )
        resposta = outro.get(reverse("partida_atual"))

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["partida"]["id"], partida_id)
        self.assertEqual(len(resposta.json()["partida"]["viradas"]), 1)

        # E agora consegue jogar nela.
        resposta = outro.post(
            reverse("virar_carta", kwargs={"partida_id": partida_id}),
            data=json.dumps({"posicao": 1}), content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)

    def test_sem_partida_salva(self):
        resposta = self.client.get(reverse("partida_atual"))
        self.assertEqual(resposta.status_code, 404)

    def test_estatisticas_ficam_no_nome(self):
        ana = entrar("Ana")
        Partida.objects.create(
            sessao="antiga", jogador=ana, status="fim", resultado="vitoria", jogadas=9,
        )
        self.assertEqual(estatisticas("outra-sessao", ana)["vitorias"], 1)
        self.assertEqual(estatisticas("outra-sessao", ana)["melhor"], 9)
        # Sem nome, ninguém vê as partidas do Ana.
        self.assertEqual(estatisticas("outra-sessao")["total"], 0)

    def test_partida_em_andamento_service(self):
        ana = entrar("Ana")
        partida = criar_partida("s1", "facil", jogador=ana)
        self.assertEqual(partida_em_andamento("s2", ana).pk, partida.pk)
        self.assertIsNone(partida_em_andamento("s2"))

    def test_service_worker_e_manifest(self):
        self.assertEqual(self.client.get(reverse("service_worker")).status_code, 200)
