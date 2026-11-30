# 🧠 Memória Bot

O **Memória Bot** é um jogo da memória desenvolvido com Django, JavaScript, HTML e CSS, com partidas contra um bot ou contra outra pessoa em dispositivos diferentes. O projeto combina lógica de jogo, comunicação entre frontend e backend e testes automatizados.

🌐 **Jogue online:** https://memoria-bot.onrender.com

## ✨ Funcionalidades

- Tabuleiro interativo de jogo da memória.
- Partidas contra um bot.
- Diferentes níveis de dificuldade.
- Contabilização dos pares encontrados pelo jogador e pelo bot.
- Registro do estado da partida e das jogadas.
- Comunicação entre o frontend e o backend por meio de endpoints.
- Animações dos eventos do bot.
- **Identificação só pelo nome** (sem senha): estatísticas e partidas ficam salvas no nome, em qualquer navegador.
- **Multiplayer online:** crie uma sala, compartilhe o código e jogue em celulares ou computadores diferentes; o tabuleiro sincroniza automaticamente.
- Partidas online usam atualização periódica do estado (polling HTTP), sem exigir Redis ou serviço adicional.
- **Ranking** entre os jogadores (3 pontos por vitória, 1 por empate).
- **Retomar partida salva** de onde parou.
- Bot mais esperto: ao não conhecer a parceira, vira uma carta ainda desconhecida em vez de repetir uma já vista.
- Ícones 🤖 (bot) e 🧑 (pessoa), placar com destaque da vez e ícone em cada par formado.
- Acessibilidade: rótulos para leitor de tela, foco visível, navegação por teclado, tabuleiro responsivo e respeito a `prefers-reduced-motion`.
- Instalável como app (PWA); veja `docs/GERAR_APK.md` para gerar o APK.
- Testes automatizados para verificar o funcionamento da lógica do jogo.

## 🛠️ Tecnologias utilizadas

- **Python** — linguagem principal do backend.
- **Django** — framework web utilizado para estruturar a aplicação.
- **JavaScript** — interatividade do tabuleiro e comunicação com o backend.
- **HTML5** — estrutura das páginas.
- **CSS3** — estilização e animações.
- **PostgreSQL** — banco de dados da aplicação em produção.
- **SQLite** — alternativa de banco de dados local, conforme a configuração do ambiente.
- **Git e GitHub** — versionamento e armazenamento do código.
- **Render** — hospedagem da aplicação.

## ⚙️ Como executar o projeto localmente

### 1. Pré-requisitos

Antes de começar, tenha instalado:

- Python 3.
- Git.
- pip.

### 2. Clone o repositório

```bash
git clone https://github.com/Evelly-Villar-10/memoria-bot.git
cd memoria-bot
```

### 3. Crie um ambiente virtual

No Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Instale as dependências

```bash
pip install -r requirements.txt
```

### 5. Execute as migrações

```bash
python manage.py migrate
```

### 6. Inicie o servidor

```bash
python manage.py runserver
```

Abra `http://127.0.0.1:8000/` no navegador. Para testar o multiplayer, use dois navegadores/dispositivos: entre com nomes diferentes, crie uma sala em um deles e informe o código no outro. Em produção, a migração nova é aplicada pelo `build.sh` durante o deploy.

**Observação:** o cadastro atual identifica jogadores apenas pelo nome, sem senha. O código da sala funciona como convite, mas não equivale a uma conta autenticada; não use nomes de outras pessoas.

Acesse no navegador:

http://127.0.0.1:8000/

## 🧪 Executando os testes

Para executar os testes automatizados do projeto, utilize:

```bash
python manage.py test
```

O Django executará os testes encontrados nos aplicativos configurados no projeto.

## 🚀 Publicação

A aplicação está hospedada no Render:

https://memoria-bot.onrender.com

O projeto utiliza um script `build.sh` para instalar as dependências, coletar os arquivos estáticos e executar as migrações do banco de dados durante a preparação da publicação.

## 📚 Objetivo do projeto

O projeto foi desenvolvido para praticar conceitos de desenvolvimento web, incluindo:

- Organização de uma aplicação com Django.
- Criação de views e URLs.
- Comunicação entre frontend e backend.
- Manipulação de dados e estado de uma partida.
- Desenvolvimento de lógica para um bot.
- Testes automatizados.
- Versionamento com Git e publicação de uma aplicação web.

---

Desenvolvido como projeto de aprendizado em programação e desenvolvimento web.


## 🔐 Configuração de produção (variáveis de ambiente)

| Variável | Em produção | Localmente |
|---|---|---|
| `DEBUG` | não defina (padrão `False`) | `DEBUG=True` |
| `SECRET_KEY` | **obrigatória**, longa e aleatória (o site não sobe sem ela) | opcional com `DEBUG=True` |
| `DATABASE_URL` | URL do PostgreSQL (sem ela os dados ficam num SQLite que o Render apaga a cada deploy) | opcional (usa SQLite) |
| `ALLOWED_HOSTS` | opcional no Render (usa `RENDER_EXTERNAL_HOSTNAME`) | padrão `localhost,127.0.0.1` |

- **`DEBUG=True`** mostra páginas de erro detalhadas (código, variáveis, configurações) a qualquer visitante: nunca em produção.
- **`SECRET_KEY`** assina sessões e cookies; se vazar, alguém pode forjar sessões. Gere uma com
  `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`.

Rodar localmente: `DEBUG=True python manage.py migrate && DEBUG=True python manage.py runserver`.
Testes: `python manage.py test`.
