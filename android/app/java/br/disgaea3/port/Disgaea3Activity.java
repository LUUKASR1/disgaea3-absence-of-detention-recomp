package br.disgaea3.port;

import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import java.io.File;
import java.util.Map;
import org.libsdl.app.SDLActivity;

/** A janela do jogo: a Activity da SDL com a biblioteca do port (libmain.so, nativo/d3_android.c). Quem a abre e o LauncherActivity. */
public class Disgaea3Activity extends SDLActivity {
    @Override protected String[] getLibraries() { return new String[] { "SDL3", "main" }; }

    @Override protected void onCreate(Bundle state) {
        getExternalFilesDir(null); // cria Android/data/br.disgaea3.port/files, onde ficam os dados do jogo
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(0); getWindow().setNavigationBarColor(0);   // o fundo opaco da barra de status as vezes ficava sobre o topo do jogo, mesmo com a barra escondida
        if (mLayout != null) {   // (null: a SDL nao carregou, e ja mostrou o erro)
            Map<String, String> ini = LauncherActivity.leIni(new File(getExternalFilesDir(null), "settings_shared.ini")); ini.putAll(LauncherActivity.leIni(new File(getExternalFilesDir(null), "recomp/settings.ini")));
            toque = Toque.liga(this, mLayout, ini);
        }
    }
    private Toque toque;
    @Override protected void onPause() { if (toque != null) toque.soltaTudo(); super.onPause(); }

    /** Sempre deitado: a janela da SDL e redimensionavel, e sem isto ela seguia a rotacao do aparelho. */
    @Override public void setOrientationBis(int w, int h, boolean redim, String dica) { super.setOrientationBis(w, h, redim, "LandscapeLeft LandscapeRight"); }

    /** Tela cheia sempre: vindo do launcher, a SDL deixava as barras do Android sobre o jogo. Repete porque o Android as vezes desfaz o
        pedido no meio da troca de janelas: ele limpa as marcas logo depois de avisar, e um pedido feito dentro do aviso se perde. */
    private void garanteTelaCheia() { View v = getWindow().getDecorView(); telaCheia(); for (int ms : new int[] { 100, 600, 2000 }) v.postDelayed(this::telaCheia, ms); }
    @Override public void onWindowFocusChanged(boolean foco) { super.onWindowFocusChanged(foco); if (foco) garanteTelaCheia(); }
    @Override public void onSystemUiVisibilityChange(int v) { super.onSystemUiVisibilityChange(v); if ((v & View.SYSTEM_UI_FLAG_HIDE_NAVIGATION) == 0) garanteTelaCheia(); }
    @SuppressWarnings("deprecation") private void telaCheia() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    /** Chamado pela d3_android.c quando o jogo termina. Se o launcher ainda existe, volta a ele; se nao, abre outro. */
    public void voltaAoLauncher() { startActivity(new Intent(this, LauncherActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP)); }

    /** O runtime guarda tudo em variaveis globais: cada partida precisa de um processo novo (android:process=":jogo"). */
    @Override protected void onDestroy() { boolean fim = isFinishing(); super.onDestroy(); if (fim) android.os.Process.killProcess(android.os.Process.myPid()); }
}
