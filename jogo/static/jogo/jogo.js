// ---------- elementos da página ----------
const painelLobby = document.getElementById("painel-lobby");
const secaoJogo = document.getElementById("jogo");
const tabuleiro = document.getElementById("tabuleiro");
const mensagem = document.getElementById("mensagem");
const placarJogador = document.getElementById("placar-jogador");
const placarBot = document.getElementById("placar-bot");
const nomeJogador = document.getElementById("nome-jogador");
const nomeBot = document.getElementById("nome-bot");
const avatarBot = document.getElementById("avatar-bot");
const ladoJogador = document.getElementById("lado-jogador");
const ladoBot = document.getElementById("lado-bot");
const contadorJogadas = document.getElementById("jogadas");
const botaoFim = document.getElementById("botao-fim");
const botaoMenu = document.getElementById("botao-menu");

const SIMBOLOS = { S: "♠", H: "♥", D: "♦", C: "♣" };
const NOMES = { 1: "A", 11: "J", 12: "Q", 13: "K" };
// Nomes por extenso, para quem usa leitor de tela.
const NOMES_EXTENSO = { 1: "Ás", 11: "Valete", 12: "Dama", 13: "Rei" };
const NAIPES_EXTENSO = { S: "espadas", H: "copas", D: "ouros", C: "paus" };

// ---------- o que o JavaScript lembra ----------
let partidaId = null;
let modo = "bot";
let nomes = { jogador: "Você", bot: "Bot" };
let vez = "jogador";
let ocupado = false;     // true enquanto uma jogada está sendo enviada ou animada
let cartasEl = [];       // os 24 botões do tabuleiro, na ordem das posições
let placar = { jogador: 0, bot: 0 };
let online = false;
let meuLado = "jogador";
let ultimaVersao = "";
let consultaSala = null;

// ---------- ferramentas ----------
function pegarCookie(nome) {
  const achado = document.cookie.split("; ").find((c) => c.startsWith(nome + "="));
  return achado ? decodeURIComponent(achado.split("=")[1]) : "";
}

function esperar(ms) {
  return new Promise((resolver) => setTimeout(resolver, ms));
}

function dizer(texto) {
  mensagem.textContent = texto;
}

async function enviar(url, dados, metodo = "POST") {
  const opcoes = {
    method: metodo,
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": pegarCookie("csrftoken"),
    },
  };
  if (metodo !== "GET") opcoes.body = JSON.stringify(dados || {});

  const resposta = await fetch(url, opcoes);
  const corpo = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    throw new Error(corpo.erro || "Algo deu errado. Recarregue a página.");
  }
  return corpo;
}

// ---------- desenhar as cartas ----------
function valorEnaipe(codigo) {
  return [parseInt(codigo.slice(0, -1), 10), codigo.slice(-1)];
}

function textoCarta(codigo) {
  const [valor, naipe] = valorEnaipe(codigo);
  return (NOMES[valor] || valor) + SIMBOLOS[naipe];
}

function descricaoCarta(codigo) {
  const [valor, naipe] = valorEnaipe(codigo);
  return `${NOMES_EXTENSO[valor] || valor} de ${NAIPES_EXTENSO[naipe]}`;
}

// Texto lido pelo leitor de tela para cada carta.
function rotular(pos, codigo, dono) {
  const el = cartasEl[pos];
  const numero = `Carta ${pos + 1}`;
  if (codigo === null) {
    el.setAttribute("aria-label", `${numero}, virada para baixo`);
  } else if (dono) {
    el.setAttribute("aria-label", `${numero}: ${descricaoCarta(codigo)}, par de ${nomes[dono]}`);
  } else {
    el.setAttribute("aria-label", `${numero}: ${descricaoCarta(codigo)}, virada`);
  }
}

function mostrarFace(pos, codigo) {
  const el = cartasEl[pos];
  el.textContent = textoCarta(codigo);
  el.classList.add("virada");
  el.classList.toggle("vermelha", "HD".includes(codigo.slice(-1)));
  el.dataset.codigo = codigo;
  rotular(pos, codigo, null);
}

function esconder(pos) {
  const el = cartasEl[pos];
  el.textContent = "";
  el.classList.remove("virada", "vermelha");
  delete el.dataset.codigo;
  rotular(pos, null, null);
}

function marcarPar(pos, dono) {
  const el = cartasEl[pos];
  el.classList.add("par-" + dono);
  el.dataset.dono = dono === "bot" && modo === "bot" ? "🤖" : dono === "bot" ? "🙋" : "🧑";
  el.disabled = true;
  rotular(pos, el.dataset.codigo || null, dono);
}

function avatarDe(quem) {
  if (quem === "jogador") return "🧑";
  return modo === "bot" ? "🤖" : "🙋";
}

function atualizarPlacar() {
  placarJogador.textContent = placar.jogador;
  placarBot.textContent = placar.bot;
}

// Destaca de quem é a vez (com borda e texto, não só com cor).
function marcarVez(quemJoga) {
  vez = quemJoga;
  ladoJogador.classList.toggle("ativo", quemJoga === "jogador");
  ladoBot.classList.toggle("ativo", quemJoga === "bot");
  ladoJogador.setAttribute("aria-current", quemJoga === "jogador" ? "true" : "false");
  ladoBot.setAttribute("aria-current", quemJoga === "bot" ? "true" : "false");
}

function textoDaVez() {
  if (modo === "pvp") return online
    ? (vez === meuLado ? "Sua vez: escolha uma carta." : `Aguardando ${nomes[vez]} jogar...`)
    : `Vez de ${nomes[vez]}: escolha uma carta.`;
  return "Sua vez: escolha uma carta.";
}

// Redesenha o tabuleiro inteiro a partir do que o servidor informou.
function desenhar(partida) {
  // Guarda qual carta tinha o foco do teclado, para não perdê-lo ao redesenhar.
  const focada = cartasEl.indexOf(document.activeElement);

  modo = partida.modo || "bot";
  nomes = partida.nomes || nomes;
  nomeJogador.textContent = nomes.jogador;
  nomeBot.textContent = nomes.bot;
  avatarBot.textContent = modo === "bot" ? "🤖" : "🙋";

  tabuleiro.innerHTML = "";
  cartasEl = [];

  partida.cartas.forEach((codigo, pos) => {
    const el = document.createElement("button");
    el.type = "button";
    el.className = "carta";
    el.addEventListener("click", () => clicar(pos));
    tabuleiro.appendChild(el);
    cartasEl.push(el);

    if (codigo !== null) {
      mostrarFace(pos, codigo);
      if (partida.dono[pos]) marcarPar(pos, partida.dono[pos]);
    } else {
      rotular(pos, null, null);
    }
  });

  placar = { ...partida.placar };
  atualizarPlacar();
  marcarVez(partida.vez || "jogador");
  contadorJogadas.textContent = partida.jogadas;
  if (online) {
    cartasEl.forEach((el) => {
      if (!el.disabled && (partida.status !== "jogando" || partida.vez !== meuLado)) el.disabled = true;
    });
  }

  if (focada >= 0 && !cartasEl[focada].disabled) cartasEl[focada].focus();
}

// ---------- reproduzir os eventos do servidor ----------
async function animar(eventos) {
  let quem = vez;

  for (const ev of eventos) {
    if (ev.tipo === "virar") {
      quem = ev.quem;
      marcarVez(quem);
      mostrarFace(ev.pos, ev.carta);
      if (ev.quem === "bot" && modo === "bot") {
        dizer("O bot virou uma carta...");
        await esperar(900);
      } else {
        await esperar(300);
      }
    } else if (ev.tipo === "erro") {
      if (modo === "pvp") {
        const proximo = quem === "jogador" ? "bot" : "jogador";
        dizer(`Não formou par. Vez de ${nomes[proximo]}...`);
      } else {
        dizer(quem === "jogador" ? "Não formou par. Vez do bot..." : "O bot errou. Sua vez!");
      }
      await esperar(1000);
      ev.pos.forEach(esconder);
    } else if (ev.tipo === "par") {
      ev.pos.forEach((p) => marcarPar(p, ev.dono));
      placar[ev.dono] += 1;
      atualizarPlacar();
      if (modo === "pvp") {
        dizer(`Par! ${nomes[ev.dono]} joga de novo.`);
      } else {
        dizer(ev.dono === "jogador" ? "Par! Jogue de novo." : "O bot fez um par!");
      }
      await esperar(800);
    } else if (ev.tipo === "fim") {
      mostrarFim(ev.resultado);
    }
  }
}

function mostrarFim(resultado) {
  let texto;
  if (modo === "pvp") {
    texto = {
      vitoria: `🎉 ${nomes.jogador} venceu!`,
      derrota: `🎉 ${nomes.bot} venceu!`,
      empate: "🤝 Empate!",
    }[resultado];
  } else {
    texto = {
      vitoria: "🎉 Você venceu!",
      derrota: "😢 O bot venceu.",
      empate: "🤝 Empate!",
    }[resultado];
  }
  dizer(texto);
  botaoFim.hidden = false;
  botaoFim.focus();
}

// ---------- ações do jogador ----------
async function clicar(pos) {
  if (ocupado) return;
  if (online && (vez !== meuLado)) return;
  if (cartasEl[pos].classList.contains("virada")) return;

  ocupado = true;
  try {
    const endpoint = online ? `/api/salas/${partidaId}/virar/` : `/api/partidas/${partidaId}/virar/`;
    const dados = await enviar(endpoint, { posicao: pos });
    await animar(dados.eventos);
    if (online) meuLado = dados.partida.meu_lado || meuLado;
    desenhar(dados.partida);   // confere com o servidor

    if (dados.partida.status !== "fim") {
      dizer(dados.partida.viradas.length === 1
        ? "Escolha a segunda carta."
        : textoDaVez());
    }
  } catch (erro) {
    dizer(erro.message);
  }
  ocupado = false;
}

// Mostra a tela de jogo para uma partida (nova ou retomada).
function abrirPartida(partida) {
  partidaId = partida.id;
  online = Boolean(partida.codigo_sala);
  meuLado = partida.meu_lado || "jogador";
  ultimaVersao = JSON.stringify(partida);
  if (consultaSala) clearInterval(consultaSala);
  painelLobby.hidden = true;
  secaoJogo.hidden = false;
  botaoFim.hidden = true;
  desenhar(partida);

  if (partida.status === "aguardando") {
    dizer(`Sala criada! Compartilhe este código: ${partida.codigo_sala}. Aguardando outra pessoa entrar...`);
  } else if (partida.status === "fim") {
    mostrarFim(partida.resultado);
  } else if (partida.viradas.length === 1) {
    dizer("Escolha a segunda carta.");
  } else {
    dizer(textoDaVez());
  }
  tabuleiro.querySelector("button:not(:disabled)")?.focus();
  if (online && partida.status !== "fim") iniciarConsultaSala();
}

function iniciarConsultaSala() {
  if (consultaSala) clearInterval(consultaSala);
  consultaSala = setInterval(async () => {
    if (!online || ocupado || !partidaId) return;
    try {
      const dados = await enviar(`/api/salas/${partidaId}/estado/`, null, "GET");
      const partida = dados.partida;
      const versao = JSON.stringify(partida);
      if (versao === ultimaVersao) return;
      ultimaVersao = versao;
      meuLado = partida.meu_lado || meuLado;
      desenhar(partida);
      if (partida.status === "aguardando") {
        dizer(`Sala ${partida.codigo_sala}: aguardando outra pessoa entrar...`);
      } else if (partida.status === "fim") {
        if (consultaSala) clearInterval(consultaSala);
        mostrarFim(partida.resultado);
      } else {
        dizer(partida.viradas.length === 1 && partida.vez === meuLado
          ? "Escolha a segunda carta."
          : textoDaVez());
      }
    } catch (erro) {
      dizer(erro.message);
    }
  }, 1000);
}

async function iniciar(corpo) {
  if (ocupado) return;
  ocupado = true;
  try {
    const dados = await enviar("/api/partidas/", corpo);
    abrirPartida(dados.partida);
  } catch (erro) {
    alert(erro.message);
  }
  ocupado = false;
}

async function continuar() {
  if (ocupado) return;
  ocupado = true;
  try {
    const dados = await enviar("/api/partidas/atual/", null, "GET");
    abrirPartida(dados.partida);
  } catch (erro) {
    alert(erro.message);
  }
  ocupado = false;
}

// ---------- ligar os botões ----------
document.querySelectorAll("[data-dificuldade]").forEach((botao) => {
  botao.addEventListener("click", () =>
    iniciar({ modo: "bot", dificuldade: botao.dataset.dificuldade }));
});

const formPvp = document.getElementById("form-pvp");
if (formPvp) {
  formPvp.addEventListener("submit", (evento) => {
    evento.preventDefault();
    iniciar({ modo: "pvp", nome2: document.getElementById("nome2").value });
  });
}

const botaoCriarSala = document.getElementById("botao-criar-sala");
if (botaoCriarSala) {
  botaoCriarSala.addEventListener("click", async () => {
    try {
      const dados = await enviar("/api/salas/criar/", {});
      abrirPartida(dados.partida);
    } catch (erro) {
      document.getElementById("erro-sala").textContent = erro.message;
    }
  });
}

const formEntrarSala = document.getElementById("form-entrar-sala");
if (formEntrarSala) {
  formEntrarSala.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    try {
      const codigo = document.getElementById("codigo-sala").value.trim().toUpperCase();
      const dados = await enviar("/api/salas/entrar/", { codigo });
      abrirPartida(dados.partida);
    } catch (erro) {
      document.getElementById("erro-sala").textContent = erro.message;
    }
  });
}

const formEntrar = document.getElementById("form-entrar");
if (formEntrar) {
  formEntrar.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    try {
      await enviar("/api/entrar/", { nome: document.getElementById("nome").value });
      location.reload();
    } catch (erro) {
      document.getElementById("erro-entrar").textContent = erro.message;
    }
  });
}

const botaoSair = document.getElementById("botao-sair");
if (botaoSair) {
  botaoSair.addEventListener("click", async () => {
    await enviar("/api/sair/", {}).catch(() => {});
    location.reload();
  });
}

const botaoContinuar = document.getElementById("botao-continuar");
if (botaoContinuar) botaoContinuar.addEventListener("click", continuar);

botaoFim.addEventListener("click", () => location.reload());
// A partida já está salva no servidor a cada jogada; basta voltar ao menu.
botaoMenu.addEventListener("click", () => location.reload());
