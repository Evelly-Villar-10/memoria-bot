import json

from django.test import Client, TestCase
from django.urls import reverse

from .models import Partida
from .regras import Carta, formam_par


class MultiplayerOnlineTest(TestCase):
    def post_json(self, client, name, data, **kwargs):
        return client.post(reverse(name, kwargs=kwargs), data=json.dumps(data), content_type="application/json")

    def test_dois_navegadores_entram_na_mesma_sala(self):
        ana, beto = Client(), Client()
        self.post_json(ana, "entrar", {"nome": "Ana"})
        self.post_json(beto, "entrar", {"nome": "Beto"})
        criada = self.post_json(ana, "criar_sala", {}).json()["partida"]
        self.assertEqual(criada["status"], "aguardando")
        entrou = self.post_json(beto, "entrar_sala", {"codigo": criada["codigo_sala"]})
        self.assertEqual(entrou.status_code, 200)
        self.assertEqual(entrou.json()["partida"]["meu_lado"], "bot")
        estado_ana = ana.get(reverse("estado_sala", kwargs={"partida_id": criada["id"]}))
        self.assertEqual(estado_ana.status_code, 200)
        self.assertEqual(estado_ana.json()["partida"]["status"], "jogando")
        self.assertEqual(estado_ana.json()["partida"]["nomes"], {"jogador": "Ana", "bot": "Beto"})

    def test_nao_jogador_nao_pode_ver_ou_jogar(self):
        ana, beto, invasor = Client(), Client(), Client()
        self.post_json(ana, "entrar", {"nome": "Ana"})
        self.post_json(beto, "entrar", {"nome": "Beto"})
        self.post_json(invasor, "entrar", {"nome": "Caio"})
        sala = self.post_json(ana, "criar_sala", {}).json()["partida"]
        self.post_json(beto, "entrar_sala", {"codigo": sala["codigo_sala"]})
        resposta = invasor.get(reverse("estado_sala", kwargs={"partida_id": sala["id"]}))
        self.assertEqual(resposta.status_code, 404)

    def test_os_dois_jogadores_conseguem_retomar_a_mesma_partida_online(self):
        nina, bianca = Client(), Client()
        self.post_json(nina, "entrar", {"nome": "Nina"})
        self.post_json(bianca, "entrar", {"nome": "Bianca"})

        sala = self.post_json(nina, "criar_sala", {}).json()["partida"]
        partida_id = sala["id"]
        self.post_json(bianca, "entrar_sala", {"codigo": sala["codigo_sala"]})
        partida = Partida.objects.get(pk=partida_id)
        sessao_original = partida.sessao

        retomada_nina = nina.get(reverse("partida_atual"))
        retomada_bianca = bianca.get(reverse("partida_atual"))

        self.assertEqual(retomada_nina.status_code, 200)
        self.assertEqual(retomada_bianca.status_code, 200)
        self.assertEqual(retomada_nina.json()["partida"]["id"], partida_id)
        self.assertEqual(retomada_bianca.json()["partida"]["id"], partida_id)
        self.assertEqual(retomada_nina.json()["partida"]["meu_lado"], "jogador")
        self.assertEqual(retomada_bianca.json()["partida"]["meu_lado"], "bot")

        # Retomar pelo segundo navegador não pode transferir a sessão da sala.
        partida.refresh_from_db()
        self.assertEqual(partida.sessao, sessao_original)

        # Os dois continuam autorizados a consultar o estado sincronizado.
        self.assertEqual(
            nina.get(reverse("estado_sala", kwargs={"partida_id": partida_id})).status_code,
            200,
        )
        self.assertEqual(
            bianca.get(reverse("estado_sala", kwargs={"partida_id": partida_id})).status_code,
            200,
        )

    def test_terceiro_jogador_nao_consegue_retomar_partida_online(self):
        nina, bianca, terceiro = Client(), Client(), Client()
        self.post_json(nina, "entrar", {"nome": "Nina"})
        self.post_json(bianca, "entrar", {"nome": "Bianca"})
        self.post_json(terceiro, "entrar", {"nome": "Caio"})

        sala = self.post_json(nina, "criar_sala", {}).json()["partida"]
        self.post_json(bianca, "entrar_sala", {"codigo": sala["codigo_sala"]})

        resposta = terceiro.get(reverse("partida_atual"))
        self.assertEqual(resposta.status_code, 404)


    def test_somente_jogador_da_vez_pode_virar(self):
        ana, beto = Client(), Client()
        self.post_json(ana, "entrar", {"nome": "Ana"})
        self.post_json(beto, "entrar", {"nome": "Beto"})
        sala = self.post_json(ana, "criar_sala", {}).json()["partida"]
        self.post_json(beto, "entrar_sala", {"codigo": sala["codigo_sala"]})
        url = reverse("virar_sala", kwargs={"partida_id": sala["id"]})
        self.assertEqual(self.post_json(beto, "virar_sala", {"posicao": 0}, partida_id=sala["id"]).status_code, 400)
        self.assertEqual(self.post_json(ana, "virar_sala", {"posicao": 0}, partida_id=sala["id"]).status_code, 200)
