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
	float window_refresh_hz(void);
}
static const char *d3_ja(const char *en) {
	if (!std::strcmp(en, "Changes the text of the Disgaea 3 options in this menu.")) return "このメニューの Disgaea 3 オプションの言語を変更します。";
	if (!std::strcmp(en, "Cheats (Disgaea 3)")) return "チート (Disgaea 3)";
	if (!std::strcmp(en, "Current HL. The safe maximum is 9,999,999.")) return "現在の HL。安全な上限は 9,999,999。";
	if (!std::strcmp(en, "English (USA) or Portuguese (Brazil). The PT-BR translation comes from the PS3 port and applies on the next launch; the launcher and F10 stay in four languages.")) return "English (USA) またはポルトガル語 (ブラジル)。PT-BR の翻訳は PS3 版ポートから取得し、次回起動時に適用されます。ランチャーと F10 は 4 言語のままです。";
	if (!std::strcmp(en, "Experimental: changes this session's memory only, nothing is written to disk. Save in a separate slot.")) return "実験的: このセッションのメモリのみを変更し、ディスクには書き込みません。別のスロットに保存してください。";
	if (!std::strcmp(en, "FSR 3.1 (experimental)")) return "FSR 3.1 (実験的)";
	if (!std::strcmp(en, "Fills current HP and SP to their current maximums, leaving the stats alone.")) return "現在の HP と SP を現在の最大値まで回復します。能力値は変えません。";
	if (!std::strcmp(en, "Filter applied to the final frame; does not affect the F10 menu.")) return "フレームの最終画像に適用されるフィルター。F10 メニューには適用されません。";
	if (!std::strcmp(en, "Filter strength")) return "フィルターの強さ";
	if (!std::strcmp(en, "Game text")) return "ゲーム内テキスト";
	if (!std::strcmp(en, "Texture mode")) return "テクスチャモード";
	if (!std::strcmp(en, "HD: upscaled textures (texturas/hd). Pixel-perfect: 1:1 PS3 portraits, maps & UI with no AI + crisp pixels (nearest). Original: game's original filtering. Toggles live (nearest applies on next scene).")) return "HD: 拡大テクスチャ (texturas/hd)。ピクセルパーフェクト: AIなしの1:1 PS3素材＋ニアレスト補間。オリジナル: 元のフィルタリング。即時切替 (ニアレストは次のシーンで適用)。";
	if (!std::strcmp(en, "Pixel-perfect##d3tm")) return "ピクセルパーフェクト##d3tm";
	if (!std::strcmp(en, "Original##d3tm")) return "オリジナル##d3tm";
	if (!std::strcmp(en, "HP/SP always full (party)")) return "HP/SP 常に最大 (パーティー)";
	if (!std::strcmp(en, "Heal party now")) return "今すぐパーティーを回復";
	if (!std::strcmp(en, "Heal##d3heal")) return "回復##d3heal";
	if (!std::strcmp(en, "How strongly the filter shows, from 0% to 100%.")) return "フィルターの適用強度 (0%〜100%)。";
	if (!std::strcmp(en, "Internal resolution")) return "内部解像度";
	if (!std::strcmp(en, "Max HP and SP, and ATK, DEF, INT, RES, SPD and HIT at 9999 on the 6 current party characters. Lasts until restored.")) return "現在のパーティー 6 人の HP/SP を最大にし、ATK、DEF、INT、RES、SPD、HIT を 9999 にします。元に戻すまで有効です。";
	if (!std::strcmp(en, "Max party status")) return "パーティーの能力を最大化";
	if (!std::strcmp(en, "Maximum (9,999,999)##d3hlmax")) return "最大 (9,999,999)##d3hlmax";
	if (!std::strcmp(en, "Money (HL)")) return "所持金 (HL)";
	if (!std::strcmp(en, "Nativ's temporal anti-aliasing. Also toggled with F4.")) return "Nativ の時間的アンチエイリアス。F4 でも切り替えられます。";
	if (!std::strcmp(en, "Picture filter")) return "画像フィルター";
	if (!std::strcmp(en, "Port menu language")) return "ポートメニューの言語";
	if (!std::strcmp(en, "Puts HL and the party's stats back to what they were when the first cheat was used this session. Does not undo a save already written.")) return "セッションで最初のチートを使った時点の HL とパーティー能力値に戻します。すでに保存したセーブは元に戻しません。";
	if (!std::strcmp(en, "Refills HP and SP to the maximum every frame: the party cannot die or spend SP. Turns off when restoring.")) return "毎フレーム HP と SP を最大まで回復します。パーティーは死なず、SP も消費しません。元に戻すとオフになります。";
	if (!std::strcmp(en, "Restore originals")) return "元の値に戻す";
	if (!std::strcmp(en, "Restore##d3restore")) return "復元##d3restore";
	if (!std::strcmp(en, "Save original textures")) return "元のテクスチャを保存";
	if (!std::strcmp(en, "Scale the game is drawn at: 3x covers the current screen (native), 6x is the maximum (6144 x 3264).")) return "ゲームを描画する倍率: 3× で現在の画面 (ネイティブ) を覆い、6× が最大 (6144×3264)。";
	if (!std::strcmp(en, "Screen scale")) return "画面の倍率";
	if (!std::strcmp(en, "Skip opening and videos")) return "オープニングと動画をスキップ";
	if (!std::strcmp(en, "Starts at the title (about 15 s instead of ~156 s). Applies the next time the game starts.")) return "タイトルまで直接開始します (~156 秒が約 15 秒に)。次回起動時に適用。";
	if (!std::strcmp(en, "Writes each shown texture to texturas/originais for later upscaling.")) return "表示した各テクスチャを texturas/originais に保存し、後で拡大できます。";
	if (!std::strcmp(en, "+1,000,000##d3hladd")) return "+1,000,000##d3hladd";
	if (!std::strcmp(en, "Apply##d3max")) return "適用##d3max";
	if (!std::strcmp(en, "Off")) return "オフ";
	if (!std::strcmp(en, "On")) return "オン";
	if (!std::strcmp(en, "Language & display")) return "言語と表示";
	if (!std::strcmp(en, "Frame rate")) return "フレームレート";
	if (!std::strcmp(en, "30 fps is the Vita's original pace; 60 fps doubles smoothness and is recommended on this PC. Applies immediately.")) return "30 fps は Vita の元の速度です。60 fps は滑らかさが2倍になり、このPCでは推奨です。即時適用。";
	if (!std::strcmp(en, "Monitor & FPS")) return "モニターとFPS";
	if (!std::strcmp(en, "Detected refresh rate and current FPS. Presentation follows the monitor automatically.")) return "検出したリフレッシュレートと現在のFPS。表示はモニターに自動追従します。";
	if (!std::strcmp(en, "Native resolution (screen scale)")) return "ネイティブ解像度 (画面倍率)";
	if (!std::strcmp(en, "Uses the smallest scale that covers the current window (3x at 1440p, 4x at 4K).")) return "現在のウィンドウを覆う最小倍率を使用します (1440p で 3×、4K で 4×)。";
	if (!std::strcmp(en, "Use now")) return "今すぐ適用";
	if (!std::strcmp(en, "Widescreen (aspect)")) return "ワイドスクリーン (比率)";
	if (!std::strcmp(en, "21:9, 32:9 or the window's aspect; the original is 16:9. Also in F10 > Display.")) return "21:9、32:9、またはウィンドウの比率。元は 16:9。F10 > Display にもあります。";
	if (!std::strcmp(en, "Window##d3ws")) return "ウィンドウ##d3ws";
	if (!std::strcmp(en, "HUD layout")) return "HUD レイアウト";
	if (!std::strcmp(en, "With widescreen: HUD at the edges (default), in the centre 16:9 frame or stretched. Also in F10 > Display.")) return "ワイドスクリーン時: HUD を端 (既定)、中央 16:9、または伸縮。F10 > Display にもあります。";
	if (!std::strcmp(en, "Edges##d3hud")) return "端##d3hud";
	if (!std::strcmp(en, "16:9 centre##d3hud")) return "中央 16:9##d3hud";
	if (!std::strcmp(en, "Stretched##d3hud")) return "伸縮##d3hud";
	if (!std::strcmp(en, "Picture fit")) return "画面の収まり";
	if (!std::strcmp(en, "How the picture fills the window: fit, stretch or fill. Also in F10 > Display.")) return "ウィンドウへの収まり方: フィット、伸ばす、埋める。F10 > Display にもあります。";
	if (!std::strcmp(en, "Fit##d3fit")) return "フィット##d3fit";
	if (!std::strcmp(en, "Stretch##d3fit")) return "伸ばす##d3fit";
	if (!std::strcmp(en, "Fill##d3fit")) return "埋める##d3fit";
	if (!std::strcmp(en, "Textures & filters")) return "テクスチャとフィルター";
	if (!std::strcmp(en, "Game & cheats")) return "ゲームとチート";
	return en;
}
static void d3_section(const char *s) {
	ImGui::TableNextRow();
	ImGui::TableNextColumn();
	ImGui::PushStyleColor(ImGuiCol_Text, ui::accent);
	ImGui::TextUnformatted(s);
	ImGui::PopStyleColor();
	ImGui::TableNextColumn();
}
static bool d3_toggle(const char *id, bool *on, const char *off, const char *on_label) {
	char a[72], b[72];
	std::snprintf(a, sizeof a, "%s##%s", off, id);
	std::snprintf(b, sizeof b, "%s##%s", on_label, id);
	const char *const ls[2] = {a, b};
	int v = *on ? 1 : 0;
	if (!ui::segmented(ls, 2, &v)) return false;
	*on = v != 0;
	return true;
}
static void d3_game_rows(void) {
	const char *flag = std::getenv("RECOMP_D3_PAGE");
	if (!flag || std::strcmp(flag, "1")) return;
	char lang[16]; settings_str("ui_lang", "pt-BR", lang, sizeof lang);
	const int is_es = !std::strncmp(lang, "es", 2), is_en = !std::strncmp(lang, "en", 2), is_ja = !std::strncmp(lang, "ja", 2);
	auto t = [is_es, is_en, is_ja](const char *pt, const char *en, const char *es) { return is_ja ? d3_ja(en) : is_es ? es : is_en ? en : pt; };
	const char *const off_lbl = t("Desligado", "Off", "Apagado"), *const on_lbl = t("Ligado", "On", "Activado");
	static const char *const lids[4] = {"pt-BR", "en", "es", "ja"};
	static const char *const lnames[4] = {"Portugues (BR)##d3l", "English##d3l", "Espanol##d3l", "日本語##d3l"};

	d3_section(t("Idioma e exibicao", "Language & display", "Idioma y pantalla"));
	{
		int li = is_ja ? 3 : is_es ? 2 : is_en ? 1 : 0;
		ui::row(t("Idioma do menu do port", "Port menu language", "Idioma del menu del port"),
			t("Muda os textos das opcoes do Disgaea 3 neste menu.", "Changes the text of the Disgaea 3 options in this menu.", "Cambia los textos de las opciones de Disgaea 3 en este menu."));
		if (ui::segmented(lnames, 4, &li)) { settings_set_str("ui_lang", lids[li]); settings_save(); }
	}
	ui::row(t("Pular abertura e videos", "Skip opening and videos", "Saltar apertura y videos"),
		t("Inicia direto no titulo (cerca de 15 s em vez de ~156 s). Aplica na proxima vez que iniciar o jogo.", "Starts at the title (about 15 s instead of ~156 s). Applies the next time the game starts.", "Inicia en el titulo (unos 15 s en vez de ~156 s). Se aplica la proxima vez que se inicie el juego."));
	{ bool on = settings_int("skip_movies", 0) != 0; if (d3_toggle("d3skip", &on, off_lbl, on_lbl)) { settings_set_int("skip_movies", on ? 1 : 0); settings_save(); } }
	ui::row(t("Taxa de quadros", "Frame rate", "Tasa de fotogramas"),
		t("30 fps e o ritmo original do Vita; 60 fps dobra a fluidez e e recomendado neste PC. Aplica na hora.", "30 fps is the Vita's original pace; 60 fps doubles smoothness and is recommended on this PC. Applies immediately.", "30 fps es el ritmo original de Vita; 60 fps duplica la fluidez y se recomienda en este PC. Se aplica al instante."));
	{
		static const char *const frn[] = {"30 fps##d3fr", "60 fps##d3fr"};
		int v = settings_int("frame_rate", 60) >= 60 ? 1 : 0;
		if (ui::segmented(frn, 2, &v)) set_frame_rate(v ? 60 : 30);
	}
	ui::row(t("Monitor e FPS", "Monitor & FPS", "Monitor y FPS"),
		t("Taxa de atualizacao detectada e FPS atual. A apresentacao acompanha o monitor automaticamente.", "Detected refresh rate and current FPS. Presentation follows the monitor automatically.", "Frecuencia detectada y FPS actuales. La presentacion sigue automaticamente al monitor."));
	{ char b[64]; std::snprintf(b, sizeof b, "%.0f Hz  -  %.0f fps", window_refresh_hz(), metrics_fps()); ImGui::TextDisabled("%s", b); }
	{
		int rs = gfx_gpu_render_scale_wanted(), mw = scale_for_window();
		ui::row(t("Resolucao nativa (escala da tela)", "Native resolution (screen scale)", "Resolucion nativa (escala de pantalla)"),
			t("Usa a menor escala que cobre a janela atual (3x em 1440p, 4x em 4K).", "Uses the smallest scale that covers the current window (3x at 1440p, 4x at 4K).", "Usa la menor escala que cubre la ventana actual (3x en 1440p, 4x en 4K)."));
		if (mw) {
			char lbl[72]; std::snprintf(lbl, sizeof lbl, "%s (%dx)##d3native", t("Usar agora", "Use now", "Usar ahora"), mw);
			ImGui::BeginDisabled(mw == rs); if (ImGui::Button(lbl)) gfx_gpu_render_scale_request(mw); ImGui::EndDisabled();
			ImGui::SameLine(); ImGui::TextDisabled("(%dx - %dx)", 960 * rs, 544 * rs);
		} else ImGui::TextDisabled("-");
	}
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
	ui::row(t("Widescreen (proporcao)", "Widescreen (aspect)", "Pantalla ancha (proporcion)"),
		t("21:9, 32:9 ou a proporcao da janela; o original e 16:9. Tambem fica em F10 > Display.", "21:9, 32:9 or the window's aspect; the original is 16:9. Also in F10 > Display.", "21:9, 32:9 o la proporcion de la ventana; el original es 16:9. Tambien en F10 > Display."));
	{
		static const char *const ids[4] = {"native", "21:9", "32:9", "window"};
		const char *const names[4] = {"16:9##d3ws", "21:9##d3ws", "32:9##d3ws", t("Janela##d3ws", "Window##d3ws", "Ventana##d3ws")};
		char cur[16]; settings_str("aspect_ratio", "native", cur, sizeof cur);
		int v = 0; for (int i = 0; i < 4; i++) if (!std::strcmp(cur, ids[i])) v = i;
		ImGui::BeginDisabled(!window_aspect_supported());
		if (ui::segmented(names, 4, &v)) { settings_set_str("aspect_ratio", ids[v]); settings_save(); }
		ImGui::EndDisabled();
	}
	if (gfx_gpu_hud_supported()) {
		ui::row(t("Layout do HUD", "HUD layout", "Diseno del HUD"),
			t("Com widescreen: HUD nas bordas (padrao), em 16:9 central ou esticado. Tambem em F10 > Display.", "With widescreen: HUD at the edges (default), in the centre 16:9 frame or stretched. Also in F10 > Display.", "Con pantalla ancha: HUD en los bordes (predeterminado), en 16:9 central o estirado. Tambien en F10 > Display."));
		static const char *const ids[3] = {"edges", "16:9", "stretch"};
		const char *const names[3] = {t("Bordas##d3hud", "Edges##d3hud", "Bordes##d3hud"), t("16:9 central##d3hud", "16:9 centre##d3hud", "16:9 central##d3hud"), t("Esticado##d3hud", "Stretched##d3hud", "Estirado##d3hud")};
		char cur[16]; settings_str("hud_layout", "edges", cur, sizeof cur);
		int v = 0; for (int i = 0; i < 3; i++) if (!std::strcmp(cur, ids[i])) v = i;
		if (ui::segmented(names, 3, &v)) { settings_set_str("hud_layout", ids[v]); settings_save(); }
	}
	ui::row(t("Preencher a tela", "Picture fit", "Ajuste de imagen"),
		t("Como a imagem preenche a janela: ajustar, esticar ou preencher. Tambem em F10 > Display.", "How the picture fills the window: fit, stretch or fill. Also in F10 > Display.", "Como la imagen llena la ventana: ajustar, estirar o rellenar. Tambien en F10 > Display."));
	{
		const char *const names[3] = {t("Ajustar##d3fit", "Fit##d3fit", "Ajustar##d3fit"), t("Esticar##d3fit", "Stretch##d3fit", "Estirar##d3fit"), t("Preencher##d3fit", "Fill##d3fit", "Rellenar##d3fit")};
		int am = window_get_aspect();
		if (ui::segmented(names, 3, &am)) window_set_aspect(am);
	}

	d3_section(t("Texturas e filtros", "Textures & filters", "Texturas y filtros"));
	ui::row(t("Modo de texturas", "Texture mode", "Modo de texturas"),
		t("HD: texturas ampliadas (texturas/hd). Pixel perfeito: retratos, mapas e UI 1:1 do PS3 sem IA + pixels nitidos (nearest). Original: filtro original do jogo. Troca na hora (nearest na proxima cena).",
		  "HD: upscaled textures (texturas/hd). Pixel-perfect: 1:1 PS3 portraits, maps & UI with no AI + crisp pixels (nearest). Original: game's original filtering. Toggles live (nearest applies on next scene).",
		  "HD: texturas ampliadas (texturas/hd). Pixel perfecto: retratos, mapas y UI 1:1 de PS3 sin IA + pixeles nitidos (nearest). Original: filtro original del juego. Cambia al instante (nearest en la proxima cena)."));
	{
		const char *const names[3] = {
			t("HD##d3tm", "HD##d3tm", "HD##d3tm"),
			t("Pixel perfeito##d3tm", "Pixel-perfect##d3tm", "Pixel perfecto##d3tm"),
			t("Original##d3tm", "Original##d3tm", "Original##d3tm"),
		};
		int nn = settings_int("tex_nearest", 0) != 0, hd = settings_int("hd_textures", 1) != 0;
		int v = nn ? 1 : (hd ? 0 : 2);
		if (ui::segmented(names, 3, &v)) {
			settings_set_int("hd_textures", v != 2 ? 1 : 0);
			settings_set_int("tex_nearest", v == 1 ? 1 : 0);
			settings_save();
		}
	}
	ui::row(t("FSR 3.1 (experimental)", "FSR 3.1 (experimental)", "FSR 3.1 (experimental)"),
		t("Anti-aliasing temporal do Nativ. Tambem pode ser alternado com F4.", "Nativ's temporal anti-aliasing. Also toggled with F4.", "Anti-aliasing temporal de Nativ. Tambien se alterna con F4."));
	{ bool on = settings_int("fsr", 0) != 0; if (d3_toggle("d3fsr", &on, off_lbl, on_lbl)) { settings_set_int("fsr", on ? 1 : 0); if (on) settings_set_int("post_aa", 0); settings_save(); } }
	ui::row(t("Filtro de imagem", "Picture filter", "Filtro de imagen"),
		t("Filtro aplicado ao quadro final; nao afeta o menu F10.", "Filter applied to the final frame; does not affect the F10 menu.", "Filtro aplicado al cuadro final; no afecta al menu F10."));
	{
		static const char *const fpt[] = {"Desligado##d3f", "CRT##d3f", "Scanlines##d3f", "Grade LCD##d3f", "Vivido##d3f", "Quente##d3f", "Frio##d3f", "Sepia##d3f", "Preto e branco##d3f", "Vinheta##d3f"};
		static const char *const fen[] = {"Off##d3f", "CRT##d3f", "Scanlines##d3f", "LCD grid##d3f", "Vivid##d3f", "Warm##d3f", "Cool##d3f", "Sepia##d3f", "Black & white##d3f", "Vignette##d3f"};
		static const char *const fes[] = {"Apagado##d3f", "CRT##d3f", "Scanlines##d3f", "Cuadricula LCD##d3f", "Vivo##d3f", "Calido##d3f", "Frio##d3f", "Sepia##d3f", "Blanco y negro##d3f", "Vineta##d3f"};
		static const char *const fja[] = {"オフ##d3f", "CRT##d3f", "スキャンライン##d3f", "LCDグリッド##d3f", "鮮やか##d3f", "暖色##d3f", "寒色##d3f", "セピア##d3f", "白黒##d3f", "ビネット##d3f"};
		const char *const *fn = is_ja ? fja : is_es ? fes : is_en ? fen : fpt;
		int v = settings_int("d3_filter", 0); if (v < 0) v = 0; if (v > 9) v = 9;
		if (ui::choice("##d3filter", fn, 10, &v)) { settings_set_int("d3_filter", v); settings_save(); }
	}
	ui::row(t("Intensidade do filtro", "Filter strength", "Intensidad del filtro"),
		t("Quanto o filtro aparece, de 0% a 100%.", "How strongly the filter shows, from 0% to 100%.", "Cuanto se nota el filtro, de 0% a 100%."));
	{ float pct = (float)settings_float("filter_strength", 0.6) * 100.0f; ImGui::SetNextItemWidth(-FLT_MIN); const bool off = settings_int("d3_filter", 0) == 0; ImGui::BeginDisabled(off); const bool ch = ImGui::SliderFloat("##d3fstr", &pct, 0.0f, 100.0f, "%.0f%%"); ImGui::EndDisabled(); if (ch) { settings_set_float("filter_strength", pct / 100.0); settings_save(); } }
	ui::row(t("Salvar texturas originais", "Save original textures", "Guardar texturas originales"),
		t("Grava cada textura exibida em texturas/originais para ampliar depois.", "Writes each shown texture to texturas/originais for later upscaling.", "Guarda cada textura mostrada en texturas/originais para ampliarla despues."));
	{ bool on = settings_int("texture_dump", 0) != 0; if (d3_toggle("d3texdump", &on, off_lbl, on_lbl)) { settings_set_int("texture_dump", on ? 1 : 0); settings_save(); } }

	d3_section(t("Jogo e cheats", "Game & cheats", "Juego y trucos"));
	ui::row(t("Texto do jogo", "Game text", "Texto del juego"),
		t("English (USA) ou Português (Brasil). A tradução PT-BR vem do port de PS3 e é aplicada na próxima inicialização; o launcher e o F10 continuam nos quatro idiomas.", "English (USA) or Portuguese (Brazil). The PT-BR translation comes from the PS3 port and applies on the next launch; the launcher and F10 stay in four languages.", "English (USA) o portugués (Brasil). La traducción PT-BR viene del port de PS3 y se aplica en el próximo inicio; el lanzador y el F10 siguen en los cuatro idiomas."));
	{
		char gtxt[16]; settings_str("game_text", "en", gtxt, sizeof gtxt);
		int gv = !std::strncmp(gtxt, "pt", 2) ? 1 : 0;
		static const char *const g_pten[2] = {"English (USA)##d3gt", "Português (Brasil)##d3gt"};
		static const char *const g_es[2] = {"English (USA)##d3gt", "Portugués (Brasil)##d3gt"};
		static const char *const g_ja[2] = {"English (USA)##d3gt", "ポルトガル語 (ブラジル)##d3gt"};
		const char *const *gnames = is_ja ? g_ja : is_es ? g_es : g_pten;
		if (ui::segmented(gnames, 2, &gv)) { settings_set_str("game_text", gv ? "pt-BR" : "en"); settings_save(); }
	}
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
	{ bool on = d3_cheat_lock_get() != 0; if (d3_toggle("d3lock", &on, off_lbl, on_lbl)) d3_cheat_lock_set(on ? 1 : 0); }
	ui::row(t("Curar o time agora", "Heal party now", "Curar el equipo ahora"),
		t("Enche HP e SP atuais ate os maximos atuais, sem mexer nos atributos.", "Fills current HP and SP to their current maximums, leaving the stats alone.", "Llena HP y SP actuales hasta sus maximos actuales, sin tocar los atributos."));
	if (ImGui::Button(t("Curar##d3heal", "Heal##d3heal", "Curar##d3heal"))) d3_cheat_heal_party();
	ui::row(t("Restaurar originais", "Restore originals", "Restaurar originales"),
		t("Volta HL e atributos do time ao que eram quando a primeira cheat foi usada nesta sessao. Nao desfaz um save ja gravado.", "Puts HL and the party's stats back to what they were when the first cheat was used this session. Does not undo a save already written.", "Devuelve HL y atributos del equipo a lo que eran cuando se uso el primer truco en esta sesion. No deshace una partida ya guardada."));
	{ bool has = d3_cheat_orig_ready() != 0; ImGui::BeginDisabled(!has); if (ImGui::Button(t("Restaurar##d3restore", "Restore##d3restore", "Restaurar##d3restore"))) d3_cheat_restore(); ImGui::EndDisabled(); }
}
