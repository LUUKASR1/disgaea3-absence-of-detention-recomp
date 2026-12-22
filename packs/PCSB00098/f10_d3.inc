/* Disgaea 3 port options: shown only when the pack sets RECOMP_D3_PAGE=1, so other games are untouched. */
extern "C" {
	uint32_t d3_cheat_hl(void);
	void d3_cheat_set_hl(uint32_t v);
	void d3_cheat_add_hl(uint32_t v);
	void d3_cheat_max_party(void);
	void d3_cheat_heal_party(void);
	void d3_cheat_restore(void);
	int d3_cheat_lock_get(void);
	void d3_cheat_lock_set(int on);
	int d3_cheat_orig_ready(void);
}
static void d3_game_rows(void) {
	const char *flag = std::getenv("RECOMP_D3_PAGE");
	if (!flag || std::strcmp(flag, "1")) return;
	char lang[16]; settings_str("ui_lang", "pt-BR", lang, sizeof lang);
	const int is_es = !std::strncmp(lang, "es", 2), is_en = !std::strncmp(lang, "en", 2);
	auto t = [is_es, is_en](const char *pt, const char *en, const char *es) { return is_es ? es : is_en ? en : pt; };
	static const char *const lids[3] = {"pt-BR", "en", "es"};
	static const char *const lnames[3] = {"Portugues (BR)##d3l", "English##d3l", "Espanol##d3l"};
	int li = is_es ? 2 : is_en ? 1 : 0;
	ui::row(t("Idioma do menu do port", "Port menu language", "Idioma del menu del port"),
		t("Muda os textos das opcoes do Disgaea 3 neste menu.", "Changes the text of the Disgaea 3 options in this menu.", "Cambia los textos de las opciones de Disgaea 3 en este menu."));
	if (ui::segmented(lnames, 3, &li)) { settings_set_str("ui_lang", lids[li]); settings_save(); }
	ui::row(t("Pular abertura e videos", "Skip opening and videos", "Saltar apertura y videos"),
		t("Inicia direto no titulo (cerca de 15 s em vez de ~156 s). Aplica na proxima vez que iniciar o jogo.", "Starts at the title (about 15 s instead of ~156 s). Applies the next time the game starts.", "Inicia en el titulo (unos 15 s en vez de ~156 s). Se aplica la proxima vez que se inicie el juego."));
	{ bool on = settings_int("skip_movies", 0) != 0; if (ui::toggle("d3skip", &on)) { settings_set_int("skip_movies", on ? 1 : 0); settings_save(); } }
	{
		int rs = gfx_gpu_render_scale_wanted(), mx = gfx_gpu_render_scale_max(); if (mx > 6) mx = 6;
		int v = rs - 1; if (v < 0) v = 0; if (v >= mx) v = mx - 1;
		ui::row(t("Resolucao interna", "Internal resolution", "Resolucion interna"),
			t("Escala em que o jogo e desenhado: 3x cobre a tela atual (nativa), 6x e o maximo (6144 x 3264).", "Scale the game is drawn at: 3x covers the current screen (native), 6x is the maximum (6144 x 3264).", "Escala en que se dibuja el juego: 3x cubre la pantalla actual (nativa), 6x es el maximo (6144 x 3264)."));
		static const char *const rn[] = {"1x##d3r", "2x##d3r", "3x##d3r", "4x##d3r", "5x##d3r", "6x##d3r"};
		if (ui::segmented(rn, mx, &v)) gfx_gpu_render_scale_request(v + 1);
		int mw = scale_for_window();
		if (mw && mw != rs) { char l[64]; std::snprintf(l, sizeof l, "%s (%dx)", t("Escala da tela", "Screen scale", "Escala de pantalla"), mw); if (ImGui::TextLink(l)) gfx_gpu_render_scale_request(mw); }
	}
	ui::row(t("Texturas HD", "HD textures", "Texturas HD"),
		t("Usa os PNGs ampliados da pasta texturas/hd; liga e desliga na hora.", "Uses the upscaled PNGs in texturas/hd; toggles live.", "Usa los PNG ampliados de texturas/hd; se activa y desactiva al instante."));
	{ bool on = settings_int("hd_textures", 1) != 0; if (ui::toggle("d3hd", &on)) { settings_set_int("hd_textures", on ? 1 : 0); settings_save(); } }
	ui::row(t("Pixels perfeitos (originais)", "Pixel-perfect (originals)", "Pixeles perfectos (originales)"),
		t("Texturas originais sem suavizacao (nearest, sem bilinear, mip suave nem anisotropico); desliga as HD enquanto estiver ligado. Aplica na proxima cena.", "Original textures with no smoothing (nearest, no bilinear, smooth mips or anisotropy); turns HD off while on. Applies on the next scene.", "Texturas originales sin suavizado (nearest, sin bilinear, mip suave ni anisotropico); apaga las HD mientras esta activo. Se aplica en la proxima escena."));
	{ bool on = settings_int("tex_nearest", 0) != 0; if (ui::toggle("d3nearest", &on)) { settings_set_int("tex_nearest", on ? 1 : 0); settings_save(); } }
	ui::row(t("Filtro de imagem", "Picture filter", "Filtro de imagen"),
		t("Filtro aplicado ao quadro final; nao afeta o menu F10.", "Filter applied to the final frame; does not affect the F10 menu.", "Filtro aplicado al cuadro final; no afecta al menu F10."));
	{
		static const char *const fpt[] = {"Desligado##d3f", "CRT##d3f", "Scanlines##d3f", "Grade LCD##d3f", "Vivido##d3f", "Quente##d3f", "Frio##d3f", "Sepia##d3f", "Preto e branco##d3f", "Vinheta##d3f"};
		static const char *const fen[] = {"Off##d3f", "CRT##d3f", "Scanlines##d3f", "LCD grid##d3f", "Vivid##d3f", "Warm##d3f", "Cool##d3f", "Sepia##d3f", "Black & white##d3f", "Vignette##d3f"};
		static const char *const fes[] = {"Apagado##d3f", "CRT##d3f", "Scanlines##d3f", "Cuadricula LCD##d3f", "Vivo##d3f", "Calido##d3f", "Frio##d3f", "Sepia##d3f", "Blanco y negro##d3f", "Vineta##d3f"};
		const char *const *fn = is_es ? fes : is_en ? fen : fpt;
		int v = settings_int("d3_filter", 0); if (v < 0) v = 0; if (v > 9) v = 9;
		if (ui::choice("##d3filter", fn, 10, &v)) { settings_set_int("d3_filter", v); settings_save(); }
	}
	ui::row(t("Intensidade do filtro", "Filter strength", "Intensidad del filtro"),
		t("Quanto o filtro aparece, de 0% a 100%.", "How strongly the filter shows, from 0% to 100%.", "Cuanto se nota el filtro, de 0% a 100%."));
	{ float pct = (float)settings_float("filter_strength", 0.6) * 100.0f; ImGui::SetNextItemWidth(-FLT_MIN); const bool off = settings_int("d3_filter", 0) == 0; ImGui::BeginDisabled(off); const bool ch = ImGui::SliderFloat("##d3fstr", &pct, 0.0f, 100.0f, "%.0f%%"); ImGui::EndDisabled(); if (ch) { settings_set_float("filter_strength", pct / 100.0); settings_save(); } }
	ui::row(t("FSR 3.1 (experimental)", "FSR 3.1 (experimental)", "FSR 3.1 (experimental)"),
		t("Anti-aliasing temporal do Nativ. Tambem pode ser alternado com F4.", "Nativ's temporal anti-aliasing. Also toggled with F4.", "Anti-aliasing temporal de Nativ. Tambien se alterna con F4."));
	{ bool on = settings_int("fsr", 0) != 0; if (ui::toggle("d3fsr", &on)) { settings_set_int("fsr", on ? 1 : 0); if (on) settings_set_int("post_aa", 0); settings_save(); } }
	ui::row(t("Salvar texturas originais", "Save original textures", "Guardar texturas originales"),
		t("Grava cada textura exibida em texturas/originais para ampliar depois.", "Writes each shown texture to texturas/originais for later upscaling.", "Guarda cada textura mostrada en texturas/originais para ampliarla despues."));
	{ bool on = settings_int("texture_dump", 0) != 0; if (ui::toggle("d3texdump", &on)) { settings_set_int("texture_dump", on ? 1 : 0); settings_save(); } }
	ui::row(t("Texto do jogo", "Game text", "Texto del juego"),
		t("English (USA). O dump europeu nao traz textos do jogo em portugues nem espanhol; esses idiomas ficam no launcher do port.", "English (USA). The European dump has no Portuguese or Spanish game text; those languages are in the port's launcher.", "English (USA). El dump europeo no trae textos del juego en portugues ni espanol; esos idiomas estan en el lanzador del port."));
	ImGui::TextDisabled("English (USA)");

	/* Cheats (Disgaea 3): API em packs/PCSB00098/hooks.c, enderecos validados no eboot 1.01. Ficam so na memoria. */
	ui::row(t("Cheats (Disgaea 3)", "Cheats (Disgaea 3)", "Trucos (Disgaea 3)"),
		t("Experimental: mexe so na memoria desta sessao, nada vai para o disco. Salve num slot separado.", "Experimental: changes this session's memory only, nothing is written to disk. Save in a separate slot.", "Experimental: cambia solo la memoria de esta sesion, nada se escribe en disco. Guarda en una ranura aparte."));
	{
		char lbl[64];
		std::snprintf(lbl, sizeof lbl, "%s: %u", t("Dinheiro (HL)", "Money (HL)", "Dinero (HL)"), (unsigned)d3_cheat_hl());
		ui::row(lbl, t("HL atual. O maximo seguro e 9.999.999.", "Current HL. The safe maximum is 9,999,999.", "HL actual. El maximo seguro es 9.999.999."));
		if (ImGui::Button(t("Maximo (9.999.999)##d3hlmax", "Maximum (9,999,999)##d3hlmax", "Maximo (9.999.999)##d3hlmax"))) d3_cheat_set_hl(9999999u);
		ImGui::SameLine();
		if (ImGui::Button(t("+1.000.000##d3hladd", "+1,000,000##d3hladd", "+1.000.000##d3hladd"))) d3_cheat_add_hl(1000000u);
	}
	ui::row(t("Status maximo do time", "Max party status", "Estado maximo del equipo"),
		t("HP e SP maximos e ATK, DEF, INT, RES, SPD e HIT em 9999 nos 6 personagens do time atual. Vale ate restaurar.", "Max HP and SP, and ATK, DEF, INT, RES, SPD and HIT at 9999 on the 6 current party characters. Lasts until restored.", "HP y SP maximos y ATK, DEF, INT, RES, SPD y HIT en 9999 en los 6 personajes del equipo actual. Dura hasta restaurar."));
	if (ImGui::Button(t("Aplicar##d3max", "Apply##d3max", "Aplicar##d3max"))) d3_cheat_max_party();
	ui::row(t("HP/SP sempre cheios (time)", "HP/SP always full (party)", "HP/SP siempre llenos (equipo)"),
		t("Reaplica HP e SP no maximo a cada quadro: o time nao morre nem gasta SP. Desliga ao restaurar.", "Refills HP and SP to the maximum every frame: the party cannot die or spend SP. Turns off when restoring.", "Rellena HP y SP al maximo en cada cuadro: el equipo no muere ni gasta SP. Se apaga al restaurar."));
	{ bool on = d3_cheat_lock_get() != 0; if (ui::toggle("d3lock", &on)) d3_cheat_lock_set(on ? 1 : 0); }
	ui::row(t("Curar o time agora", "Heal party now", "Curar el equipo ahora"),
		t("Enche HP e SP atuais ate os maximos atuais, sem mexer nos atributos.", "Fills current HP and SP to their current maximums, leaving the stats alone.", "Llena HP y SP actuales hasta sus maximos actuales, sin tocar los atributos."));
	if (ImGui::Button(t("Curar##d3heal", "Heal##d3heal", "Curar##d3heal"))) d3_cheat_heal_party();
	ui::row(t("Restaurar originais", "Restore originals", "Restaurar originales"),
		t("Volta HL e atributos do time ao que eram quando a primeira cheat foi usada nesta sessao. Nao desfaz um save ja gravado.", "Puts HL and the party's stats back to what they were when the first cheat was used this session. Does not undo a save already written.", "Devuelve HL y atributos del equipo a lo que eran cuando se uso el primer truco en esta sesion. No deshace una partida ya guardada."));
	{ bool has = d3_cheat_orig_ready() != 0; ImGui::BeginDisabled(!has); if (ImGui::Button(t("Restaurar##d3restore", "Restore##d3restore", "Restaurar##d3restore"))) d3_cheat_restore(); ImGui::EndDisabled(); }
}
