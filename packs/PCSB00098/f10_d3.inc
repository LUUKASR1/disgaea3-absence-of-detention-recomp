/* Disgaea 3 port options: shown only when the pack sets RECOMP_D3_PAGE=1, so other games are untouched. */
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
	ui::row(t("FSR 3.1 (experimental)", "FSR 3.1 (experimental)", "FSR 3.1 (experimental)"),
		t("Anti-aliasing temporal do Nativ. Tambem pode ser alternado com F4.", "Nativ's temporal anti-aliasing. Also toggled with F4.", "Anti-aliasing temporal de Nativ. Tambien se alterna con F4."));
	{ bool on = settings_int("fsr", 0) != 0; if (ui::toggle("d3fsr", &on)) { settings_set_int("fsr", on ? 1 : 0); if (on) settings_set_int("post_aa", 0); settings_save(); } }
	ui::row(t("Salvar texturas originais", "Save original textures", "Guardar texturas originales"),
		t("Grava cada textura exibida em texturas/originais para ampliar depois.", "Writes each shown texture to texturas/originais for later upscaling.", "Guarda cada textura mostrada en texturas/originais para ampliarla despues."));
	{ bool on = settings_int("texture_dump", 0) != 0; if (ui::toggle("d3texdump", &on)) { settings_set_int("texture_dump", on ? 1 : 0); settings_save(); } }
	ui::row(t("Texto do jogo", "Game text", "Texto del juego"),
		t("English (USA). O dump europeu nao traz textos do jogo em portugues nem espanhol; esses idiomas ficam no launcher do port.", "English (USA). The European dump has no Portuguese or Spanish game text; those languages are in the port's launcher.", "English (USA). El dump europeo no trae textos del juego en portugues ni espanol; esos idiomas estan en el lanzador del port."));
	ImGui::TextDisabled("English (USA)");
}
