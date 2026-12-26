/* O que o codigo do jogo (libjogo.so, montada no aparelho) usa do runtime (libmain.so). O resto do runtime fica escondido.
 * Incluido antes de cada .c do runtime (construir_apk.py). Um HOOK novo no pack.toml entra aqui: sem isso a libjogo.so nao liga. GPL-2.0+ */
#ifndef D3_EXPORTA_H
#define D3_EXPORTA_H
#include <stdint.h>
struct Cpu;
#pragma GCC visibility push(default)
extern uint8_t *recomp_mem;
extern __thread uint32_t recomp_excl_addr, recomp_excl_val, recomp_tpidruro;
extern __thread int recomp_excl_valid;
extern __thread uint64_t recomp_excl_val64;
void recomp_call_external(struct Cpu *c, uint32_t addr);
void recomp_unimplemented(struct Cpu *c, uint32_t addr);
void recomp_missed_jump(struct Cpu *c, uint32_t addr, int thumb);
void recomp_register_module(const char *name, void (*(*lookup)(uint32_t))(struct Cpu *), const char *(*import_name)(uint32_t), int (*is_arm)(uint32_t));
void recomp_hook_gxm_register(struct Cpu *c);
void recomp_hook_d3_movie_open(struct Cpu *c);
void recomp_hook_d3_movie_close(struct Cpu *c);
void recomp_hook_d3_frame(struct Cpu *c);
void recomp_hook_d3_cam_poll(struct Cpu *c);
void recomp_hook_d3_cam_rot(struct Cpu *c);
int recomp_hook_sai_d3_opcoes(struct Cpu *c);
void recomp_hook_d3_janela(struct Cpu *c);
void recomp_hook_d3_texto(struct Cpu *c);
void recomp_hook_d3_mao(struct Cpu *c);
void recomp_hook_d3_mao2(struct Cpu *c);
void recomp_hook_d3_nivel(struct Cpu *c);
void recomp_ihook_d3_controle(struct Cpu *c, int reg);
void recomp_ihook_d3_aspect(struct Cpu *c, int reg);
void recomp_ihook_d3_movie_active(struct Cpu *c, int reg);
void recomp_ihook_d3_movie_audio_end(struct Cpu *c, int reg);
#pragma GCC visibility pop
#endif
