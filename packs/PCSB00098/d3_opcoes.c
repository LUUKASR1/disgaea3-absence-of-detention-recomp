/* As opcoes do port dentro da tela Opcoes do proprio jogo (PCSB00098, EU 1.01), com as janelas e a letra dele.
 * fn_81086a7c(x, y) e a tela inteira: uma chamada por quadro, que le o controle, muda e desenha, e devolve 1 ao sair. L e R
 * passam para as paginas daqui; nelas o gancho desenha a pagina e a funcao do jogo nao roda (recomp.py, "sai_"). */
#include "d3_ui.h"
#include "d3_personagens.h"
#include "d3_botoes.h"

int d3op_valor[OP_N], d3op_pedido[OP_N], d3op_max[OP_N];
__attribute__((constructor)) static void inicia(void) {
	for (int i = 0; i < OP_N; i++) d3op_pedido[i] = -1;
	d3op_valor[OP_MOUSE] = d3op_valor[OP_CAMERA] = d3op_valor[OP_DEDO] = 1; d3op_valor[OP_SENS] = 10;   /* ate a janela ler as configuracoes */
}
uint32_t d3_cheat_hl(void); void d3_cheat_set_hl(uint32_t v); void d3_cheat_add_hl(uint32_t v); void d3_cheat_max_party(void); void d3_cheat_heal_party(void);
void d3_cheat_restore(void); int d3_cheat_pode(void); int d3_cheat_lock_get(void); void d3_cheat_lock_set(int on); int d3_cheat_orig_ready(void);

enum { P_JOGO, P_SISTEMA, P_VIDEO, P_FILTROS, P_CONTROLE, P_TECLAS, P_TROFEUS, P_CHEATS, P_PESSOAS, P_N };
enum { C_HL1 = 100, C_HLMAX, C_STATUS, C_CHEIO, C_CURA, C_RESTAURA, C_GOLPE, C_HLFIXO, C_EXP, C_SAIR };
static int liga(int id) { return id == C_CHEIO || id == C_GOLPE || id == C_HLFIXO || id == C_EXP; }   /* cheats com valor; os outros sao botoes */
static const char *t2(const char *pt, const char *en) { return d3_ingles() ? en : pt; }
#define T(a, b) { a, b }
typedef struct { int pag, id, padrao; const char *nome[2], *ajuda[2]; const char *v[10][2]; } Item;
#define LD { T("Desl", "Off"), T("Lig", "On") }
static const Item itens[] = {
	{ P_SISTEMA, OP_TEXTO, 1, T("Texto do jogo", "Game text"), T("Vale na próxima vez que o jogo abrir.", "Applies the next time the game opens."), { T("English", "English"), T("Português", "Português") } },
	{ P_SISTEMA, OP_FPS30, 1, T("Quadros por segundo", "Frame rate"), T("30 é o ritmo do Vita. 60 é mais suave.", "30 is the Vita's pace. 60 is smoother."), { T("30", "30"), T("60", "60") } },
	{ P_SISTEMA, OP_VOLUME, 10, T("Volume geral", "Master volume"), T("O volume de tudo, além dos volumes do jogo.", "Everything's volume, on top of the game's own."), {{0}} },
	{ P_SISTEMA, OP_PULAR, 0, T("Pular a abertura", "Skip the opening"), T("Vale na próxima vez que o jogo abrir.", "Applies the next time the game opens."), LD },
	{ P_SISTEMA, OP_OSD, 0, T("Mostrar o FPS", "Show the FPS"), T("Detalhado mostra o tempo de cada quadro.", "Detailed shows the time of each frame."), { T("Desl", "Off"), T("Simples", "Simple"), T("Detalhado", "Detailed"), T("Texto completo", "Full text") } },
	{ P_SISTEMA, OP_CANTO, 0, T("Lugar do FPS", "FPS position"), T("O canto da tela onde o contador fica.", "The corner of the screen for the counter."), { T("Alto, esquerda", "Top left"), T("Alto, direita", "Top right"), T("Baixo, esquerda", "Bottom left"), T("Baixo, direita", "Bottom right") } },
	{ P_SISTEMA, OP_F10, 0, T("Idioma dos menus", "Menu language"), T("Vale para as opções e os textos do port.", "Applies to the port menus and labels."), { T("Português", "Português"), T("English", "English"), T("Español", "Español"), T("Japonês", "Japanese") } },
#ifdef __ANDROID__
	{ P_SISTEMA, C_SAIR, -1, T("Sair do jogo", "Quit game"), T("Fecha o jogo e volta ao launcher.", "Closes the game and returns to the launcher."), {{0}} },
#else
	{ P_SISTEMA, C_SAIR, -1, T("Sair do jogo", "Quit game"), T("Fecha o jogo e volta à área de trabalho.", "Closes the game and returns to the desktop."), {{0}} },
#endif
	{ P_VIDEO, OP_CHEIA, 1, T("Tela cheia", "Full screen"), T("Tela cheia sem bordas ou janela.", "Borderless full screen or a window."), LD },
	{ P_VIDEO, OP_ESCALA, 2, T("Resolução interna", "Internal resolution"), T("3x cobre um monitor 1440p, 4x um 4K.", "3x covers a 1440p display, 4x a 4K one."), { T("1x", "1x"), T("2x", "2x"), T("3x", "3x"), T("4x", "4x"), T("5x", "5x"), T("6x", "6x") } },
#ifdef __ANDROID__
	{ P_VIDEO, OP_PROPORCAO, 0, T("Proporção", "Aspect ratio"), T("4:3 preenche telas 4:3; 21:9 amplia telas largas.", "4:3 fills 4:3 screens; 21:9 widens wide screens."), { T("16:9", "16:9"), T("21:9", "21:9"), T("32:9", "32:9"), T("Tela", "Screen"), T("4:3", "4:3") } },
#else
	{ P_VIDEO, OP_PROPORCAO, 0, T("Proporção", "Aspect ratio"), T("Mostra mais do mapa em telas largas.", "Shows more of the map on wide screens."), { T("16:9", "16:9"), T("21:9", "21:9"), T("32:9", "32:9"), T("Janela", "Window") } },
#endif
	{ P_VIDEO, OP_HUD, 0, T("Menus em tela larga", "Menus on wide screens"), T("Onde os menus ficam em 21:9 e 32:9.", "Where menus go in 21:9 and 32:9."), { T("Bordas", "Edges"), T("Centro", "Center"), T("Esticado", "Stretched") } },
	{ P_VIDEO, OP_AJUSTE, 0, T("Preencher a tela", "Picture fit"), T("Como a imagem ocupa a janela.", "How the picture fills the window."), { T("Ajustar", "Fit"), T("Esticar", "Stretch"), T("Preencher", "Fill") } },
	{ P_VIDEO, OP_SUAVE, 1, T("Suavização", "Anti-aliasing"), T("FSR 3.1 é experimental.", "FSR 3.1 is experimental."), { T("Nenhuma", "None"), T("Simples", "Simple"), T("FSR 3.1", "FSR 3.1") } },
	{ P_VIDEO, OP_ANISO, 4, T("Filtro anisotrópico", "Anisotropic filter"), T("Deixa o chão distante mais nítido.", "Keeps the distant ground sharp."), { T("Desl", "Off"), T("2x", "2x"), T("4x", "4x"), T("8x", "8x"), T("16x", "16x") } },
	{ P_FILTROS, OP_TEXTURAS, 0, T("Texturas", "Textures"), T("HD usa o seu pack. Pixel usa a arte do PS3.", "HD uses your pack. Pixel uses the PS3 art."), { T("HD", "HD"), T("Pixel", "Pixel"), T("Original", "Original") } },
	{ P_FILTROS, OP_FILTRO, 0, T("Filtro de imagem", "Picture filter"), T("Vale para a imagem inteira.", "Applies to the whole picture."), { T("Nenhum", "None"), T("CRT", "CRT"), T("Linhas", "Scanlines"), T("Grade LCD", "LCD grid"), T("Vívido", "Vivid"), T("Quente", "Warm"), T("Frio", "Cool"), T("Sépia", "Sepia"), T("P&B", "B&W"), T("Vinheta", "Vignette") } },
	{ P_FILTROS, OP_FORCA, 6, T("Força do filtro", "Filter strength"), T("Quanto o filtro aparece.", "How strongly the filter shows."), {{0}} },
	{ P_FILTROS, OP_NITIDEZ, 4, T("Nitidez", "Sharpness"), T("Realça os detalhes.", "Brings out details."), {{0}} },
	{ P_CONTROLE, OP_MOUSE, 1, T("Mouse no jogo", "Mouse in the game"), T("Clique esquerdo confirma e anda. Direito volta. Meio abre o menu.", "Left click confirms and walks. Right goes back. Middle opens the menu."), LD },
	{ P_CONTROLE, OP_CAMERA, 1, T("Câmera com o mouse", "Mouse camera"), T("Arraste com o botão direito ou o do meio.", "Drag with the right or the middle button."), LD },
	{ P_CONTROLE, OP_SENS, 10, T("Velocidade da câmera", "Camera speed"), T("Vale para o mouse.", "For the mouse."), {{0}} },
	{ P_CONTROLE, OP_FIXA, 0, T("Câmera na batalha", "Battle camera"), T("Cada batalha começa como você deixou a última.", "Each battle starts the way you left the last one."), { T("Do jogo", "Game default"), T("Manter zoom", "Keep zoom"), T("Zoom e giro", "Zoom and angle") } },
	{ P_CONTROLE, OP_DEDO, 1, T("Esconder a mãozinha", "Hide the hand"), T("Com o mouse em uso, só o ponteiro aparece.", "While the mouse is in use only the pointer shows."), LD },
	{ P_CONTROLE, OP_ICONES, 0, T("Botões na tela", "Buttons shown"), T("Automático segue o aparelho em uso.", "Automatic follows the device in use."), { T("Automático", "Automatic"), T("PlayStation", "PlayStation"), T("Xbox", "Xbox"), T("Teclas", "Keys") } },
	{ P_CHEATS, C_HL1, -1, T("Ganhar 1.000.000 de HL", "Get 1,000,000 HL"), T("Fica no save quando você salvar.", "Kept in your save when you save."), {{0}} },
	{ P_CHEATS, C_HLMAX, -1, T("HL no máximo", "Maximum HL"), T("Fica no save quando você salvar.", "Kept in your save when you save."), {{0}} },
	{ P_CHEATS, C_STATUS, -1, T("Status do time em 9999", "Party stats at 9999"), T("Os 6 personagens do time atual.", "The 6 characters of the current party."), {{0}} },
	{ P_CHEATS, C_CHEIO, -1, T("HP e SP sempre cheios", "HP and SP always full"), T("O time não morre nem gasta SP.", "The party cannot die or spend SP."), LD },
	{ P_CHEATS, C_GOLPE, -1, T("Derrotar com 1 golpe", "One hit kills"), T("Os inimigos ficam com 1 de HP.", "Enemies are left with 1 HP."), LD },
	{ P_CHEATS, C_HLFIXO, -1, T("HL nunca diminui", "HL never drops"), T("Compre sem gastar.", "Buy without spending."), LD },
	{ P_CHEATS, C_EXP, -1, T("Multiplicador de EXP", "EXP multiplier"), T("Vale para a EXP ganha daqui em diante.", "For the EXP earned from now on."), { T("x1", "x1"), T("x2", "x2"), T("x4", "x4"), T("x8", "x8"), T("x16", "x16"), T("x32", "x32"), T("x64", "x64"), T("x128", "x128"), T("x256", "x256"), T("x1024", "x1024") } },
	{ P_CHEATS, C_CURA, -1, T("Curar o time", "Heal the party"), T("Enche HP e SP agora.", "Fills HP and SP now."), {{0}} },
	{ P_CHEATS, C_RESTAURA, -1, T("Desfazer os cheats", "Undo the cheats"), T("Volta HL e status ao que eram nesta sessão.", "Puts HL and stats back as they were this session."), {{0}} },
};
enum { NI = (int)(sizeof itens / sizeof *itens) };

/* Como se ganha cada um; os nomes ficam no original, como nos guias. 0: o texto do proprio trofeu. */
static const char *const tr_pt[54] = {
	"Conquiste todos os outros troféus.", "Passe pelos níveis 1 a 100 de um Mundo dos Itens sem sair.", "Consiga um troféu na Loja de Troféus do 90º nível.",
	"Passe pelos níveis 1 a 100 de um item da Terra da Carnificina.", "Comece o jogo.", "Conclua o capítulo 1.", "Conclua o capítulo 2.", "Conclua o capítulo 3.",
	"Conclua o capítulo 4.", "Conclua o capítulo 5.", "Conclua o capítulo 6.", "Conclua o capítulo 7.", "Conclua o capítulo final.", "Conclua a história de Raspberyl.",
	"Conclua a história da Majin Academy.", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
	"Pegue todos os baús da Sala do Tesouro no Mundo dos Itens.", "Fale com o Deus Gato no topo da Torre do Tesouro.", "Pegue todos os baús da Pirataria Reversa.",
	"Roube todos os Inocentes na Pirataria Reversa.", "Roube os Inocentes e pegue os baús na Pirataria Reversa.", "Cause mais de 1.000.000 de dano.", "Cause mais de 100.000.000 de dano.",
	"Cause mais de 10.000.000.000 de dano.", "Contra-ataque mais de 10 vezes.", "Limpe Painéis Geo com 5 trocas de cor seguidas.", "Limpe Blocos Geo com 10 trocas de cor seguidas.",
	"Jogue por mais de 10 horas sem parar.", "Seja atingido pelo ABC Gum.", "Derrote um inimigo com 10 combos ou mais.", "Pule 100 vezes dentro da academia.",
	"Derrote um inimigo com uma torre de 10 andares.", "Encontre Axel no Mundo dos Itens.", "Force a Assembleia a aprovar o seu pedido.", "Passe de 255 combos em batalha.",
	"Capture um inimigo durante a batalha.", "Use Magichange 5 vezes em uma batalha.", "Receba 4 vezes e ande mais de 20 painéis.", "Receba 9 vezes e ande mais de 60 painéis." };

static int pag, lin[P_N], tr_topo, tr_filtro;
static int sair_certeza;                                   /* Sair do jogo foi escolhido uma vez: a segunda fecha, qualquer outra coisa desiste */
int d3_sair;                                               /* atomico: a janela fecha o jogo (f10_d3.inc) */
uint64_t guest_time_us(void);                              /* runtime/gfx/display.c */
static TrofeuInfo tr[128]; static int ntr;
static D3Icone icone[8]; static int nicone; static atomic_int icone_vivo;
static pthread_mutex_t ictrava = PTHREAD_MUTEX_INITIALIZER;
static atomic_int aberta;                                  /* a tela Opcoes esta na tela: em 21:9 e 32:9 ela vai inteira no centro (o modo Bordas do Nativ separa as janelas) */
extern int (*pack_hud)(void);
static int hud_inteiro(void) { if (atomic_load(&aberta) <= 0) return 0; atomic_fetch_sub(&aberta, 1); return 1; }
__attribute__((constructor)) static void liga_hud(void) { pack_hud = hud_inteiro; }
static atomic_int fps_vivo, fps_onde;
int d3_opcoes_fps(void) { if (atomic_load(&fps_vivo) <= 0) return 0; atomic_fetch_sub(&fps_vivo, 1); return atomic_load(&fps_onde); }
static int no_canto(void) {                                /* na linha Lugar do FPS ele fica no canto, para se ver a escolha */
	int k = 0; if (pag != P_SISTEMA) return 0;
	for (int i = 0; i < NI; i++) if (itens[i].pag == P_SISTEMA && k++ == lin[P_SISTEMA]) return itens[i].id == OP_CANTO;
	return 0;
}
int d3_icones(D3Icone *v, int max) {                       /* chamada pelo overlay, na thread da janela, a cada imagem */
	if (atomic_load(&icone_vivo) <= 0) return 0;
	atomic_fetch_sub(&icone_vivo, 1);
	pthread_mutex_lock(&ictrava); int n = nicone < max ? nicone : max; memcpy(v, icone, (size_t)n * sizeof *v); pthread_mutex_unlock(&ictrava);
	return n;
}

static const int vezes[10] = { 1, 2, 4, 8, 16, 32, 64, 128, 256, 1024 };
static int qual_vez(void) { int i = 9; while (i && vezes[i] != d3_ch_exp(0)) i--; return i; }
static int valor(const Item *it) { return it->id == C_CHEIO ? d3_cheat_lock_get() : it->id == C_GOLPE ? d3_ch_golpe(-1) : it->id == C_HLFIXO ? d3_ch_hl(-1) : it->id == C_EXP ? qual_vez() : it->id >= 100 ? 0 : __atomic_load_n(&d3op_valor[it->id], __ATOMIC_RELAXED); }
static int quantos(const Item *it) {
	if (it->id == OP_VOLUME || it->id == OP_FORCA || it->id == OP_NITIDEZ) return 11;
	if (it->id == OP_SENS) return 31;
	int n = 0; while (n < 10 && it->v[n][0]) n++;
	const int m = it->id < OP_N ? __atomic_load_n(&d3op_max[it->id], __ATOMIC_RELAXED) : 0;
	return m && m < n ? m : n;
}
static void poe(const Item *it, int v) {
	if (it->id == C_CHEIO) { d3_cheat_lock_set(v); return; }
	if (it->id == C_GOLPE) { d3_ch_golpe(v); return; }
	if (it->id == C_HLFIXO) { d3_ch_hl(v); return; }
	if (it->id == C_EXP) { d3_ch_exp(vezes[v]); return; }
	__atomic_store_n(&d3op_valor[it->id], v, __ATOMIC_RELAXED); __atomic_store_n(&d3op_pedido[it->id], v, __ATOMIC_RELEASE);
}
static void escreve(const Item *it, char *b, size_t n) {
	const int v = valor(it), q = quantos(it);
	if (it->id == C_SAIR) { snprintf(b, n, "%s", sair_certeza ? t2("[Confirmar]", "[Confirm]") : ""); return; }
	if (it->id >= 100 && !liga(it->id)) { b[0] = 0; if (it->id == C_HLMAX && d3_cheat_pode()) snprintf(b, n, "%u", d3_cheat_hl()); return; }
	if (it->id == OP_SENS) snprintf(b, n, "[%d%%]", v * 10);
	else if (q == 11) snprintf(b, n, "[%d%%]", v * 10);
	else snprintf(b, n, "[%s]", v >= 0 && v < q ? it->v[v][d3_ingles()] : "?");
}
static int age(const Item *it) {                           /* as linhas que sao botoes; 0: nada a fazer */
	switch (it->id) {
	case C_HL1: d3_cheat_add_hl(1000000); return 1;
	case C_HLMAX: d3_cheat_set_hl(9999999); return 1;
	case C_STATUS: d3_cheat_max_party(); return 1;
	case C_CURA: d3_cheat_heal_party(); return 1;
	case C_RESTAURA: if (!d3_cheat_orig_ready()) return 0; d3_cheat_restore(); return 1;
	case C_SAIR: if (sair_certeza) __atomic_store_n(&d3_sair, 1, __ATOMIC_RELEASE); sair_certeza = 1; return 1;
	}
	return 0;
}

static void guia(Cpu *c) {                                 /* a pagina atual, no alto a direita */
	static const char *const nome[P_N][2] = { T("Opções do jogo", "Game settings"), T("Jogo", "Game"), T("Vídeo", "Video"), T("Filtros", "Filters"), T("Controles", "Controls"), T("Teclas", "Keys"), T("Troféus", "Trophies"), T("Cheats", "Cheats"), T("Personagens", "Characters") };
	char b[80]; snprintf(b, sizeof b, "%s  %d/%d", nome[pag][d3_ingles()], pag + 1, P_N);
	ui_janela(c, 505, 16, 35, 423, 40);
	char g[24] = "[L/R]"; const char *l = d3_tecla_nome[8], *r = d3_tecla_nome[9];
	if (d3_botoes_modo() == D3B_TECLAS && *l && *r && strlen(l) + strlen(r) < 14) snprintf(g, sizeof g, "[%s/%s]", l, r); else if (d3_botoes_modo() == D3B_XBOX) snprintf(g, sizeof g, "[LB/RB]");
	ui_linha(c, 515, 22, 20, 403, COR_NORMAL, b, g);
}
static void caixa_dicas(Cpu *c, const char *a, const char *b) {
	ui_janela(c, 668, 420, 35, 260, 68);
	if (a) ui_texto(c, 678, 426, 20, COR_NORMAL, 1, a);
	if (b) ui_texto(c, 678, 454, 20, COR_NORMAL, 1, b);
}

static void pagina_itens(Cpu *c) {
	const Item *l[16]; int n = 0; for (int i = 0; i < NI && n < 15; i++) if (itens[i].pag == pag) l[n++] = &itens[i];
	int *k = &lin[pag];
	if (ui_botao(c, B_CIMA) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + n - 1) % n; }
	else if (ui_botao(c, B_BAIXO) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + 1) % n; }
	if (l[*k]->id != C_SAIR) sair_certeza = 0;
	const Item *it = l[*k]; const int pode = pag != P_CHEATS || d3_cheat_pode(), q = quantos(it), lista = it->id < 100 && q == 11, fino = it->id == OP_SENS;
	const int e = ui_botao(c, B_ESQ), d = ui_botao(c, B_DIR), x = ui_botao(c, (int)ui_bt_confirma());
	if (!pode) { if (x == 2) { ui_usado(c); ui_som(c, S_VOLTA); } }
	else if (it->id >= 100 && !liga(it->id)) { if (x == 2) { ui_usado(c); ui_som(c, age(it) ? S_CONFIRMA : S_VOLTA); } }
	else if (q > 1 && (lista || fino ? e > 0 || d > 0 : e == 2 || d == 2 || x == 2)) {
		int v = valor(it) + (e > 0 && d == 0 && x != 2 ? -1 : 1);
		if (lista || fino) { const int m = fino; v = v < m ? m : v >= q ? q - 1 : v; } else v = (v + q) % q;
		ui_usado(c); ui_som(c, S_CONFIRMA); poe(it, v);
	}
	else if (ui_botao(c, B_QUAD) == 2 && pag != P_CHEATS) { ui_usado(c); ui_som(c, S_CONFIRMA); for (int i = 0; i < n; i++) if (l[i]->padrao >= 0) poe(l[i], l[i]->padrao); }
	ui_janela(c, 32, 16, 35, 465, n * 28 + 12);
	for (int i = 0; i < n; i++) {
		char b[64]; escreve(l[i], b, sizeof b);
		ui_linha(c, 42, 22 + i * 28, 20, 445, !pode || (l[i]->id == C_RESTAURA && !d3_cheat_orig_ready()) ? COR_FRACA : COR_NORMAL, l[i]->nome[d3_ingles()], b);
	}
	ui_mao(c, 42, 22 + *k * 28, 10);
	if (pag == P_CHEATS) caixa_dicas(c, t2("× Voltar", "× Back"), 0); else caixa_dicas(c, t2("□ Padrão", "□ Default"), t2("× Voltar", "× Back"));
	if (sair_certeza) ui_ajuda(c, t2("Aperte de novo para sair. O que não foi salvo se perde.", "Press again to quit. Anything not saved is lost."));
	else ui_ajuda(c, pode ? it->ajuda[d3_ingles()] : t2("Carregue um save para usar.", "Load a save to use this."));
}

/* ---- as teclas: a janela publica os nomes (f10_d3.inc) e entrega a tecla apertada enquanto uma acao espera (pack_tecla) */
char d3_tecla_nome[D3T_N][24]; int d3_tecla_espera = -1, d3_tecla_padrao;
extern int (*pack_tecla)(int aperta, int tecla); void window_kb_bind(int i, uint32_t k);   /* ui/window.c */
static int tecla(int aperta, int k) {
	const int i = __atomic_load_n(&d3_tecla_espera, __ATOMIC_ACQUIRE); if (!aperta || i < 0) return 0;
	if (k != 0x1b && !(k >= 0x4000003A && k <= 0x40000045)) window_kb_bind(i, (uint32_t)k);   /* Esc cancela; F1 a F12 sao do Nativ */
	__atomic_store_n(&d3_tecla_espera, -1, __ATOMIC_RELEASE); return 1;
}
__attribute__((constructor)) static void liga_tecla(void) { pack_tecla = tecla; }
static const char *tecla_nome(int i) {
	static const char *const pt[][2] = { { "Space", "Espaço" }, { "Return", "Enter" }, { "Up", "Seta cima" }, { "Down", "Seta baixo" }, { "Left", "Seta esquerda" }, { "Right", "Seta direita" },
		{ "Left Shift", "Shift esquerdo" }, { "Right Shift", "Shift direito" }, { "Left Ctrl", "Ctrl esquerdo" }, { "Right Ctrl", "Ctrl direito" }, { "Left Alt", "Alt esquerdo" }, { "Right Alt", "Alt direito" } };
	if (!d3_tecla_nome[i][0]) return t2("Nenhuma", "None");
	if (!d3_ingles()) for (size_t k = 0; k < sizeof pt / sizeof *pt; k++) if (!strcmp(pt[k][0], d3_tecla_nome[i])) return pt[k][1];
	return d3_tecla_nome[i];
}
static void pagina_teclas(Cpu *c) {
	static const char *const acao[D3T_N][2] = { T("Andar para cima", "Move up"), T("Andar para baixo", "Move down"), T("Andar para a esquerda", "Move left"), T("Andar para a direita", "Move right"), T("X (confirmar)", "X (confirm)"), T("Bolinha (voltar)", "Circle (back)"),   /* por extenso: o simbolo viraria a propria tecla */
		T("Quadrado", "Square"), T("Triângulo (menu)", "Triangle (menu)"), T("L", "L"), T("R", "R"), T("Start", "Start"), T("Select", "Select"), T("Direcional para cima", "D-pad up"), T("Direcional para baixo", "D-pad down"), T("Direcional esquerdo", "D-pad left"), T("Direcional direito", "D-pad right") };
	static const char *const padrao[D3T_N] = { "W", "S", "A", "D", "Space", "C", "F", "E", "Q", "R", "Return", "Tab", "Up", "Down", "Left", "Right" };
	enum { VIS = 14, NL = D3T_N + 1 }; static int topo; static time_t desde; int *k = &lin[P_TECLAS];
	int espera = __atomic_load_n(&d3_tecla_espera, __ATOMIC_ACQUIRE);
	if (espera >= 0) { if (time(0) - desde > 8 || ui_botao(c, (int)ui_bt_volta()) == 2) { __atomic_store_n(&d3_tecla_espera, espera = -1, __ATOMIC_RELEASE); ui_usado(c); ui_som(c, S_VOLTA); } }
	else if (ui_botao(c, B_CIMA) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + NL - 1) % NL; }
	else if (ui_botao(c, B_BAIXO) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + 1) % NL; }
	else if (ui_botao(c, (int)ui_bt_confirma()) == 2) {
		ui_usado(c); ui_som(c, S_CONFIRMA);
		if (!*k) __atomic_store_n(&d3_tecla_padrao, 1, __ATOMIC_RELEASE); else { desde = time(0); __atomic_store_n(&d3_tecla_espera, espera = *k - 1, __ATOMIC_RELEASE); }
	}
	if (*k < topo) topo = *k;
	if (*k >= topo + VIS) topo = *k - VIS + 1;
	int igual = 1; for (int i = 0; i < D3T_N; i++) if (strcmp(d3_tecla_nome[i], padrao[i])) igual = 0;
	ui_janela(c, 32, 16, 35, 465, VIS * 28 + 12);
	for (int i = topo; i < topo + VIS; i++) {
		char b[40]; if (!i) snprintf(b, sizeof b, "%s", igual ? t2("[Em uso]", "[In use]") : ""); else snprintf(b, sizeof b, espera == i - 1 ? "[...]" : "[%s]", tecla_nome(i - 1));
		ui_linha(c, 42, 22 + (i - topo) * 28, 20, 445, espera == i - 1 && i ? COR_AZUL : COR_NORMAL, i ? acao[i - 1][d3_ingles()] : t2("WASD + Espaço", "WASD + Space"), b);
	}
	ui_mao(c, 42, 22 + (*k - topo) * 28, 10);
	caixa_dicas(c, t2("○ Trocar", "○ Change"), t2("× Voltar", "× Back"));
	ui_ajuda(c, espera >= 0 ? t2("Aperte a nova tecla. Esc cancela.", "Press the new key. Esc cancels.") : !*k ? t2("Põe todas as teclas no padrão, de uma vez.", "Puts every key back to the default at once.") : t2("Confirme e aperte a nova tecla.", "Confirm, then press the new key."));
}

/* ---- os personagens do save: o valor muda na tela e so entra com o botao de confirmar */
static void milhar(uint32_t v, char *b) { char s[16]; const int n = snprintf(s, sizeof s, "%u", v); int o = 0; for (int i = 0; i < n; i++) { if (i && (n - i) % 3 == 0) b[o++] = d3_ingles() ? ',' : '.'; b[o++] = s[i]; } b[o] = 0; }
static void pagina_pessoas(Cpu *c) {
	static const char *const campo[10][2] = { T("Nível", "Level"), T("Mana", "Mana"), T("HP base", "Base HP"), T("SP base", "Base SP"), T("ATK base", "Base ATK"), T("DEF base", "Base DEF"), T("INT base", "Base INT"), T("RES base", "Base RES"), T("HIT base", "Base HIT"), T("SPD base", "Base SPD") };
	static int quem, editando, acel, parado; static uint32_t novo; int *k = &lin[P_PESSOAS], l[48]; const int n = d3_p_lista(l, 48), pode = n && d3_cheat_pode();
	if (quem >= n) quem = 0;
	const int e = ui_botao(c, B_ESQ), d = ui_botao(c, B_DIR), x = ui_botao(c, (int)ui_bt_confirma()), f = *k - 1, i = n ? l[quem] : 0;
	if (e || d) parado = 0; else if (++parado > 20) acel = 0;
	if (ui_botao(c, B_CIMA) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + 10) % 11; editando = 0; }
	else if (ui_botao(c, B_BAIXO) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + 1) % 11; editando = 0; }
	else if (!pode) { if (x == 2) { ui_usado(c); ui_som(c, S_VOLTA); } }
	else if (!*k) { if (e > 0 || d > 0 || x == 2) { ui_usado(c); ui_som(c, S_ANDA); quem = (quem + (e > 0 && d <= 0 ? n - 1 : 1)) % n; } }
	else if (e > 0 || d > 0) {
		const uint32_t min = f ? f > 1 : d3_p_le(i, 0), max = d3_p_max(f), base = f == 0 ? 1 : f == 1 ? 1000 : 10, passo = base * (acel > 40 ? 1000 : acel > 24 ? 100 : acel > 9 ? 10 : 1);
		if (!editando) { novo = d3_p_le(i, f); editando = 1; acel = 0; }
		acel++; if (d > 0) novo = novo >= max || max - novo < passo ? max : novo + passo; else novo = novo <= min || novo - min < passo ? min : novo - passo;
		ui_usado(c); ui_som(c, S_ANDA);
	}
	else if (ui_botao(c, B_QUAD) == 2) { ui_usado(c); ui_som(c, S_ANDA); novo = d3_p_max(f); editando = 1; }
	else if (x == 2) { ui_usado(c); ui_som(c, editando && d3_p_poe(c, i, f, novo) ? S_CONFIRMA : S_VOLTA); editando = 0; }
	ui_janela(c, 32, 16, 35, 465, 11 * 28 + 12);
	for (int j = 0; j < 11; j++) {
		char b[80] = "", s[64]; const int este = editando && j == *k;
		if (pode && !j) { d3_p_nome(i, s, sizeof s); snprintf(b, sizeof b, "[%s]  %d/%d", s, quem + 1, n); }
		else if (pode) { milhar(este ? novo : d3_p_le(i, j - 1), s); snprintf(b, sizeof b, "[%s]", s); }
		ui_linha(c, 42, 22 + j * 28, 20, 445, !pode ? COR_FRACA : este ? COR_AZUL : COR_NORMAL, j ? campo[j - 1][d3_ingles()] : t2("Personagem", "Character"), b);
	}
	ui_mao(c, 42, 22 + *k * 28, 10);
	caixa_dicas(c, *k ? t2("□ Máximo", "□ Maximum") : 0, t2("× Voltar", "× Back"));
	ui_ajuda(c, !pode ? t2("Carregue um save para usar.", "Load a save to use this.") : editando ? t2("○ grava. Outra linha desiste.", "○ saves it. Another line gives up.") : !*k ? t2("Esquerda e direita trocam de personagem.", "Left and right change the character.")
		: *k == 1 ? t2("O nível só pode subir.", "The level can only go up.") : t2("Esquerda e direita mudam o valor.", "Left and right change the value."));
}

static void pagina_trofeus(Cpu *c) {
	static int quadro; if (quadro++ % 30 == 0 || !ntr) ntr = trophy_lista(tr, 128);
	int l[128], n = 0, feitos = 0, pts = 0, todos = 0;
	for (int i = 0; i < ntr; i++) {
		const int p = tr[i].grau == 2 ? 90 : tr[i].grau == 3 ? 30 : tr[i].grau == 4 ? 15 : 0;
		todos += p; if (tr[i].tem) { feitos++; pts += p; }
		if (!tr_filtro || (tr_filtro == 1) == tr[i].tem) l[n++] = i;
	}
	enum { VIS = 5 }; int *k = &lin[P_TROFEUS];
	if (*k >= n) *k = n ? n - 1 : 0;
	if (n && ui_botao(c, B_CIMA) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + n - 1) % n; }
	else if (n && ui_botao(c, B_BAIXO) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = (*k + 1) % n; }
	else if (n && ui_botao(c, B_ESQ) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = *k > VIS ? *k - VIS : 0; }
	else if (n && ui_botao(c, B_DIR) > 0) { ui_usado(c); ui_som(c, S_ANDA); *k = *k + VIS < n ? *k + VIS : n - 1; }
	else if (ui_botao(c, B_QUAD) == 2) { ui_usado(c); ui_som(c, S_CONFIRMA); tr_filtro = (tr_filtro + 1) % 3; *k = tr_topo = 0; return; }
	if (*k < tr_topo) tr_topo = *k;
	if (*k >= tr_topo + VIS) tr_topo = *k - VIS + 1;
	char b[160], v[64];
	snprintf(b, sizeof b, "%d/%d", feitos, ntr); snprintf(v, sizeof v, t2("%d%% da platina", "%d%% to platinum"), todos ? pts * 100 / todos : 0);
	ui_janela(c, 32, 16, 35, 465, 40); ui_linha(c, 42, 22, 20, 445, COR_NORMAL, b, v);
	ui_janela(c, 32, 60, 35, 896, VIS * 84 + 8);
	static const char *const grau[5][2] = { T("", ""), T("Platina", "Platinum"), T("Ouro", "Gold"), T("Prata", "Silver"), T("Bronze", "Bronze") };
	static const char *const filtro[3][2] = { T("Todos", "All"), T("Conquistados", "Earned"), T("Faltando", "Missing") };
	D3Icone ic[8]; int ni = 0;
	for (int i = 0; i < VIS && tr_topo + i < n; i++) {
		const TrofeuInfo *t = &tr[l[tr_topo + i]]; const int y = 66 + i * 84;
		ui_linha(c, 136, y + 6, 20, 782, t->tem ? COR_NORMAL : COR_FRACA, t->nome, grau[t->grau >= 1 && t->grau <= 4 ? t->grau : 0][d3_ingles()]);
		const char *como = !d3_ingles() && ntr == 54 && t->id < 54 && tr_pt[t->id] ? tr_pt[t->id] : t->texto;
		for (int k2 = 0; k2 < 2 && *como; k2++) {          /* em ate duas linhas, cortando num espaco */
			char b2[100]; size_t m = strlen(como), usa; const size_t cabe = 84;
			if (m > cabe) { m = cabe; while (m > 40 && como[m] != ' ') m--; if (k2 || como[m] != ' ') while (m > 1 && ((uint8_t)como[m] & 0xC0) == 0x80) m--; }
			usa = m; snprintf(b2, sizeof b2, "%.*s%s", (int)m, como, k2 && como[usa] ? "..." : "");
			ui_texto(c, 136, y + 36 + k2 * 20, 20, t->tem ? COR_AZUL : COR_FRACA, 0.75f, b2);
			como += usa; while (*como == ' ') como++;
		}
		ic[ni++] = (D3Icone){ t->id, 54, y + 4, 72, !t->tem };
	}
	if (n) ui_mao(c, 42, 66 + (*k - tr_topo) * 84 + 8, 10);
	else ui_texto(c, 128, 74, 20, COR_NORMAL, 1, tr_filtro == 1 ? t2("Nenhum troféu ainda.", "No trophies yet.") : t2("Não falta nenhum. Parabéns!", "None missing. Congratulations!"));
	pthread_mutex_lock(&ictrava); memcpy(icone, ic, sizeof ic); nicone = ni; pthread_mutex_unlock(&ictrava); atomic_store(&icone_vivo, 16);
	if (n && tr[l[*k]].tem && tr[l[*k]].quando) {
		const time_t s = (time_t)(tr[l[*k]].quando / 1000000u) - 62135596800ll; const struct tm *q = localtime(&s); char dia[40] = "";
		if (q) strftime(dia, sizeof dia, d3_ingles() ? "%Y-%m-%d %H:%M" : "%d/%m/%Y %H:%M", q);
		snprintf(b, sizeof b, "%s %s    □ %s", t2("Conquistado em", "Earned on"), dia, filtro[tr_filtro][d3_ingles()]);
	} else snprintf(b, sizeof b, "%s    □ %s", n ? t2("Falta conquistar.", "Not earned yet.") : "", filtro[tr_filtro][d3_ingles()]);
	ui_ajuda(c, b);
}

int recomp_hook_sai_d3_opcoes(Cpu *c) {
	d3_mouse_opcoes = 1; atomic_store(&aberta, 8); ui_idioma(c);
	static uint64_t antes; const uint64_t agora = guest_time_us(); if (agora - antes > 500000) sair_certeza = 0; antes = agora;   /* a tela foi fechada e aberta de novo */
	if (RD32(0x83607b24u)) return 0;                       /* a escolha do icone do save, dentro da tela do jogo */
	const int espera = pag == P_TECLAS && __atomic_load_n(&d3_tecla_espera, __ATOMIC_ACQUIRE) >= 0;
	const int e = ui_botao(c, B_L) == 2 || ui_botao(c, B_L1) == 2, d = ui_botao(c, B_R) == 2 || ui_botao(c, B_R1) == 2;
	if ((e || d) && !espera) { ui_usado(c); ui_som(c, S_ANDA); pag = (pag + (d ? 1 : P_N - 1)) % P_N; sair_certeza = 0; }
	if (sair_certeza && ui_botao(c, (int)ui_bt_volta()) == 2) { ui_usado(c); ui_som(c, S_VOLTA); sair_certeza = 0; }
	else if (pag && !espera && ui_botao(c, (int)ui_bt_volta()) == 2) { pag = 0; return 0; }   /* a funcao do jogo ve o mesmo botao e sai */
	atomic_store(&fps_onde, pag == P_TROFEUS ? 2 : !no_canto()); atomic_store(&fps_vivo, 16);
	guia(c);
	if (!pag) return 0;
	if (pag == P_TROFEUS) { d3_mouse_opcoes = 2; pagina_trofeus(c); } else if (pag == P_TECLAS) pagina_teclas(c); else if (pag == P_PESSOAS) pagina_pessoas(c); else pagina_itens(c);
	c->r[0] = 0; return 1;
}
