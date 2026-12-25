/*
 * O codigo do jogo nao vem no app: o launcher o monta no aparelho, a partir da copia do usuario (aparelho/montar.py), numa
 * biblioteca a parte, a libjogo.so. Aqui ela e aberta, e o runtime passa a enxergar as funcoes dela. GPL-2.0 ou posterior.
 */
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include "rt.h"

static GuestFn (*jogo_lookup)(uint32_t);
static const char *(*jogo_import_name)(uint32_t);
GuestFn recomp_lookup(uint32_t a) { return jogo_lookup(a); }
const char *recomp_import_name(uint32_t a) { return jogo_import_name(a); }

/* o endereco de entrada do jogo (em hexadecimal), ou 0 e o motivo em erro */
const char *d3_jogo_abre(const char *caminho, char *erro, size_t n) {
	void *h = dlopen(caminho, RTLD_NOW | RTLD_LOCAL);
	if (!h) { snprintf(erro, n, "%s", dlerror()); return 0; }
	jogo_lookup = (GuestFn (*)(uint32_t))dlsym(h, "d3_jogo_lookup");
	jogo_import_name = (const char *(*)(uint32_t))dlsym(h, "d3_jogo_import_name");
	const char *entrada = (const char *)dlsym(h, "d3_jogo_entrada");
	if (!jogo_lookup || !jogo_import_name || !entrada) { snprintf(erro, n, "libjogo.so incompleta"); return 0; }
	return entrada;
}
