/*
 * Os decodificadores H.264, AAC e MP3 do Android (MediaCodec, NDK) atras dos nomes do libavcodec que video.c e audiodec.c
 * do Nativ chamam (compat/libavcodec/avcodec.h). GPL-2.0 ou posterior.
 *
 * O MediaCodec e assincrono: a saida de um pacote chega alguns pacotes depois. No video isso nao muda nada (cada quadro leva
 * o pts do seu pacote, como os quadros reordenados do hardware do Vita). No audio o jogo espera um bloco de PCM por
 * pacote, entao o atraso inicial sai como silencio, e dai em diante e um bloco por pacote.
 */
#include <libavcodec/avcodec.h>
#include <media/NdkMediaCodec.h>
#include <media/NdkMediaFormat.h>
#include <stdio.h>
#include <string.h>

enum { FQ = 64, PTSQ = 256, FLEX420 = 0x7F420888 };
typedef struct D3Dec {
	const AVCodec *codec; AMediaCodec *mc;
	AVFrame *q[FQ]; unsigned qh, qt;            /* quadros prontos */
	int64_t pts[PTSQ]; uint64_t nin, nout;      /* pts do pacote n; o MediaCodec recebe n * 1000 us */
	int started, eos_in, eos_out, audio, owed;  /* owed: blocos de PCM devidos ao jogo */
	int w, h, stride, slice, color, cl, ct, range, std, trc;
	int img; struct { uint32_t off; int32_t col, row; } pl[3];   /* onde fica cada plano (Y, U, V), pelo image-data do Android */
	int rate, ch, float_pcm;
} D3Dec;

static const AVCodec codecs[] = { { AV_CODEC_ID_H264, "video/avc" }, { AV_CODEC_ID_AAC, "audio/mp4a-latm" }, { AV_CODEC_ID_MP3, "audio/mpeg" } };
const AVCodec *avcodec_find_decoder(enum AVCodecID id) { for (int i = 0; i < 3; i++) if (codecs[i].id == id) return &codecs[i]; return 0; }

AVPacket *av_packet_alloc(void) { return calloc(1, sizeof(AVPacket)); }
void av_packet_free(AVPacket **p) { free(*p); *p = 0; }
void av_packet_unref(AVPacket *p) { p->data = 0; p->size = 0; p->pts = p->dts = AV_NOPTS_VALUE; }
AVFrame *av_frame_alloc(void) { return calloc(1, sizeof(AVFrame)); }
void av_frame_unref(AVFrame *f) { free(f->mem); memset(f, 0, sizeof *f); }
void av_frame_free(AVFrame **f) { if (*f) { av_frame_unref(*f); free(*f); } *f = 0; }

AVCodecContext *avcodec_alloc_context3(const AVCodec *codec) {
	AVCodecContext *c = calloc(1, sizeof *c); if (!c) return 0;
	if (!(c->priv = calloc(1, sizeof(D3Dec)))) { free(c); return 0; }
	c->priv->codec = codec; c->priv->audio = codec->id != AV_CODEC_ID_H264;
	return c;
}

static void read_format(D3Dec *d) {   /* o formato da saida, quando o decodificador o anuncia ou muda */
	AMediaFormat *f = AMediaCodec_getOutputFormat(d->mc); if (!f) return;
	int32_t v;
#define GET(k, dst) if (AMediaFormat_getInt32(f, k, &v)) dst = v
	if (d->audio) {
		int enc = 2; GET("pcm-encoding", enc); d->float_pcm = enc == 4;
		GET(AMEDIAFORMAT_KEY_SAMPLE_RATE, d->rate); GET(AMEDIAFORMAT_KEY_CHANNEL_COUNT, d->ch);
	} else {
		GET(AMEDIAFORMAT_KEY_WIDTH, d->w); GET(AMEDIAFORMAT_KEY_HEIGHT, d->h); GET(AMEDIAFORMAT_KEY_COLOR_FORMAT, d->color);
		d->stride = d->w; d->slice = d->h; d->cl = d->ct = 0;
		GET(AMEDIAFORMAT_KEY_STRIDE, d->stride); GET("slice-height", d->slice);
		GET("color-range", d->range); GET("color-standard", d->std);
		int32_t l, t, r, b;
		if (AMediaFormat_getRect(f, "crop", &l, &t, &r, &b) && r > l && b > t) { d->cl = l; d->ct = t; d->w = r - l + 1; d->h = b - t + 1; }
		if (d->stride < d->w) d->stride = d->w;
		if (d->slice < d->h) d->slice = d->h;
		/* image-data = MediaImage2: tipo (1 = YUV), planos, largura, altura, bits, bits alocados; e por plano: inicio, passo da coluna,
		 * passo da linha, subamostragem x e y. E o unico jeito de saber a ordem das cores: o formato flexivel (0x7F420888) da MediaTek
		 * vem em I420, e o de outros em NV12 */
		void *im = 0; size_t in = 0; uint32_t m[21]; d->img = 0;
		if (AMediaFormat_getBuffer(f, "image-data", &im, &in) && im && in >= sizeof m) {
			memcpy(m, im, sizeof m); d->img = m[0] == 1 && m[1] >= 3 && m[4] == 8 && m[5] == 8;
			for (int i = 0; i < 3; i++) {
				const uint32_t *q = m + 6 + 5 * i; d->pl[i].off = q[0]; d->pl[i].col = (int32_t)q[1]; d->pl[i].row = (int32_t)q[2];
				if (d->pl[i].col < 1 || d->pl[i].row < 1 || q[3] != (i ? 2u : 1u) || q[4] != (i ? 2u : 1u)) d->img = 0;
			}
			if (d->pl[0].col != 1) d->img = 0;
		}
	}
#undef GET
	fprintf(stderr, "    mediacodec: %s\n", AMediaFormat_toString(f));
	AMediaFormat_delete(f);
}

int avcodec_open2(AVCodecContext *c, const AVCodec *codec, void *opts) {
	(void)opts; D3Dec *d = c->priv;
	if (!(d->mc = AMediaCodec_createDecoderByType(codec->mime))) { fprintf(stderr, "    mediacodec: sem decodificador para %s\n", codec->mime); return -1; }
	AMediaFormat *f = AMediaFormat_new();
	AMediaFormat_setString(f, AMEDIAFORMAT_KEY_MIME, codec->mime);
	if (d->audio) {
		d->rate = c->sample_rate ? c->sample_rate : 48000; d->ch = c->channels ? c->channels : 2;
		AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_SAMPLE_RATE, d->rate); AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_CHANNEL_COUNT, d->ch);
		if (c->is_adts) AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_IS_ADTS, 1);
		if (c->extradata) AMediaFormat_setBuffer(f, "csd-0", c->extradata, (size_t)c->extradata_size);
	} else {
		d->w = c->width ? c->width : 960; d->h = c->height ? c->height : 544;
		AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_WIDTH, d->w); AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_HEIGHT, d->h);
		AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_COLOR_FORMAT, FLEX420);
		AMediaFormat_setInt32(f, "low-latency", 1);
	}
	media_status_t r = AMediaCodec_configure(d->mc, f, 0, 0, 0);
	AMediaFormat_delete(f);
	if (r == AMEDIA_OK) r = AMediaCodec_start(d->mc);
	if (r != AMEDIA_OK) { fprintf(stderr, "    mediacodec: %s nao abriu (%d)\n", codec->mime, r); return -1; }
	d->started = 1;
	return 0;
}

static void drop_queue(D3Dec *d) { while (d->qh != d->qt) { AVFrame *f = d->q[d->qh++ % FQ]; av_frame_free(&f); } }
void avcodec_free_context(AVCodecContext **pc) {
	AVCodecContext *c = *pc; if (!c) return;
	D3Dec *d = c->priv;
	if (d) { drop_queue(d); if (d->mc) { if (d->started) AMediaCodec_stop(d->mc); AMediaCodec_delete(d->mc); } free(d); }
	free(c->extradata); free(c); *pc = 0;
}
void avcodec_flush_buffers(AVCodecContext *c) {
	D3Dec *d = c->priv; if (!d->started) return;
	drop_queue(d); AMediaCodec_flush(d->mc);
	d->nin = d->nout = 0; d->eos_in = d->eos_out = d->owed = 0;
}

static AVFrame *video_frame(D3Dec *d, const uint8_t *p, size_t n) {
	const int w = d->w & ~1, h = d->h & ~1, cw = w / 2, ch = h / 2, s = d->stride;
	const int planar = d->color == 19;   /* 19 = I420; 21 e os flexiveis dos fabricantes = NV12 */
	const size_t yo = (size_t)d->ct * s + d->cl, co = (size_t)d->slice * s, cs = planar ? s / 2 : s;
	size_t need = planar ? co + 2 * cs * (size_t)(d->slice / 2) : co + cs * (size_t)(d->ct / 2 + ch - 1) + (size_t)d->cl + (size_t)w;
	size_t o[3] = {0};
	if (d->img) {
		need = 0;
		for (int i = 0; i < 3; i++) {
			const int k = i ? 2 : 1; o[i] = d->pl[i].off + (size_t)(d->ct / k) * d->pl[i].row + (size_t)(d->cl / k) * d->pl[i].col;
			const size_t e = o[i] + (size_t)(h / k - 1) * d->pl[i].row + (size_t)(w / k - 1) * d->pl[i].col + 1; if (e > need) need = e;
		}
	}
	if (need > n) { static int said; if (!said++) fprintf(stderr, "    mediacodec: quadro de %zu bytes, esperava %zu (%dx%d, passo %d, fatia %d, cor %d)\n", n, need, d->w, d->h, s, d->slice, d->color); return 0; }
	AVFrame *f = av_frame_alloc(); if (!f) return 0;
	if (!(f->mem = malloc((size_t)w * h * 3 / 2))) { free(f); return 0; }
	uint8_t *Y = f->mem, *U = Y + (size_t)w * h, *V = U + (size_t)cw * ch;
	if (d->img) {
		for (int y = 0; y < h; y++) memcpy(Y + (size_t)y * w, p + o[0] + (size_t)y * d->pl[0].row, (size_t)w);
		for (int i = 1; i < 3; i++) for (int y = 0; y < ch; y++) {
			const uint8_t *row = p + o[i] + (size_t)y * d->pl[i].row; uint8_t *dst = (i == 1 ? U : V) + (size_t)y * cw; const int col = d->pl[i].col;
			if (col == 1) memcpy(dst, row, (size_t)cw); else for (int x = 0; x < cw; x++) dst[x] = row[(size_t)x * col];
		}
	} else {
	for (int y = 0; y < h; y++) memcpy(Y + (size_t)y * w, p + yo + (size_t)y * s, (size_t)w);
	for (int y = 0; y < ch; y++) {
		const uint8_t *row = p + co + (size_t)(d->ct / 2 + y) * cs;
		if (planar) { memcpy(U + (size_t)y * cw, row + d->cl / 2, (size_t)cw); memcpy(V + (size_t)y * cw, row + cs * (size_t)(d->slice / 2) + d->cl / 2, (size_t)cw); }
		else { row += d->cl & ~1; for (int x = 0; x < cw; x++) { U[(size_t)y * cw + x] = row[2 * x]; V[(size_t)y * cw + x] = row[2 * x + 1]; } }
	}
	}
	f->data[0] = Y; f->data[1] = U; f->data[2] = V; f->linesize[0] = w; f->linesize[1] = f->linesize[2] = cw;
	f->width = w; f->height = h; f->format = AV_PIX_FMT_YUV420P;
	f->colorspace = d->std == 1 ? AVCOL_SPC_BT709 : 6; f->color_range = d->range == 1 ? AVCOL_RANGE_JPEG : 1;
	f->color_primaries = f->color_trc = f->colorspace;
	return f;
}
static AVFrame *audio_frame(int ch, int ns, int fmt, const uint8_t *p, size_t n) {   /* p nulo: silencio */
	AVFrame *f = av_frame_alloc(); if (!f) return 0;
	if (!(f->mem = calloc(1, n ? n : 1))) { free(f); return 0; }
	if (p) memcpy(f->mem, p, n);
	f->data[0] = f->mem; f->extended_data = 0; f->format = fmt; f->nb_samples = ns; f->ch_layout.nb_channels = ch;
	f->pts = f->best_effort_timestamp = AV_NOPTS_VALUE;
	return f;
}

/* o que o decodificador ja tem pronto vai para a fila; espera ate wait_us pelo primeiro. 1 = chegou algo */
static int drain(D3Dec *d, int64_t wait_us) {
	int got = 0;
	while (!d->eos_out && d->qt - d->qh < FQ) {
		AMediaCodecBufferInfo bi;
		ssize_t i = AMediaCodec_dequeueOutputBuffer(d->mc, &bi, got ? 0 : wait_us);
		if (i == AMEDIACODEC_INFO_OUTPUT_FORMAT_CHANGED) { read_format(d); continue; }
		if (i == AMEDIACODEC_INFO_OUTPUT_BUFFERS_CHANGED) continue;
		if (i < 0) break;
		size_t cap = 0; uint8_t *p = AMediaCodec_getOutputBuffer(d->mc, (size_t)i, &cap);
		if (p && bi.size > 0) {
			AVFrame *f;
			if (d->audio) { const int b = d->float_pcm ? 4 : 2; f = audio_frame(d->ch, bi.size / (b * d->ch), d->float_pcm ? AV_SAMPLE_FMT_FLT : AV_SAMPLE_FMT_S16, p + bi.offset, (size_t)bi.size); }
			else if ((f = video_frame(d, p + bi.offset, (size_t)bi.size))) f->pts = f->best_effort_timestamp = d->pts[(uint64_t)(bi.presentationTimeUs / 1000) % PTSQ];
			if (f) { d->q[d->qt++ % FQ] = f; got = 1; }
			d->nout++;
		}
		if (bi.flags & AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM) d->eos_out = 1;
		AMediaCodec_releaseOutputBuffer(d->mc, (size_t)i, false);
	}
	return got;
}

int avcodec_send_packet(AVCodecContext *c, const AVPacket *p) {   /* p nulo: fim do fluxo (escoa o que falta) */
	D3Dec *d = c->priv; if (!d->started) return -1;
	if (d->eos_in) return AVERROR_EOF;
	const int end = !p || !p->data || p->size <= 0;
	ssize_t i = -1;
	for (int tries = 0; tries < 60 && i < 0; tries++) if ((i = AMediaCodec_dequeueInputBuffer(d->mc, 5000)) < 0) drain(d, 0);
	if (i < 0) { static int said; if (said++ < 4) fprintf(stderr, "    mediacodec: a entrada nao liberou (%zd)\n", i); return AVERROR(EAGAIN); }
	if (end) { d->eos_in = 1; return AMediaCodec_queueInputBuffer(d->mc, (size_t)i, 0, 0, d->nin * 1000, AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM) == AMEDIA_OK ? 0 : -1; }
	size_t cap = 0; uint8_t *in = AMediaCodec_getInputBuffer(d->mc, (size_t)i, &cap);
	const int fits = in && cap >= (size_t)p->size;
	if (fits) memcpy(in, p->data, (size_t)p->size);
	d->pts[d->nin % PTSQ] = p->pts;
	media_status_t r = AMediaCodec_queueInputBuffer(d->mc, (size_t)i, 0, fits ? (size_t)p->size : 0, d->nin * 1000, 0);
	d->nin++; d->owed = 1;
	return r == AMEDIA_OK && fits ? 0 : AVERROR_INVALIDDATA;
}

int avcodec_receive_frame(AVCodecContext *c, AVFrame *f) {
	D3Dec *d = c->priv; if (!d->started) return -1;
	if (d->audio && !d->owed) return AVERROR(EAGAIN);   /* um bloco por pacote: o resto fica na fila */
	drain(d, 0);
	if (d->qh == d->qt) {
		if (d->eos_in) { for (int k = 0; k < 10 && !d->eos_out && !drain(d, 50000); k++) ; }
		else if (d->audio) drain(d, 4000);
		else drain(d, d->nin - d->nout > 4 ? 25000 : 1000);   /* atraso normal do hardware: nao segura o jogo */
	}
	if (d->audio) d->owed = 0;
	AVFrame *q = d->qh != d->qt ? d->q[d->qh++ % FQ] : 0;
	if (!q) {
		if (d->eos_out) return AVERROR_EOF;
		if (!d->audio || !(q = audio_frame(d->ch, 1024, AV_SAMPLE_FMT_S16, 0, (size_t)d->ch * 2048))) return AVERROR(EAGAIN);
	}
	*f = *q; free(q);
	f->extended_data = f->data;
	return 0;
}
