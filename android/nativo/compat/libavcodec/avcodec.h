/*
 * O pedaco da API do libavcodec que o runtime do Nativ usa (video.c e audiodec.c), feito com o decodificador do proprio
 * Android (MediaCodec): d3_mediacodec.c. Nao e o FFmpeg; so os nomes sao os mesmos. GPL-2.0 ou posterior.
 */
#ifndef D3_AVCODEC_H
#define D3_AVCODEC_H
#include <stdint.h>
#include <stdlib.h>
#include <errno.h>

#define AV_INPUT_BUFFER_PADDING_SIZE 64
#define AV_NOPTS_VALUE INT64_MIN
#define AVERROR(e) (-(e))
#define AVERROR_EOF (-0x20464f45)
#define AVERROR_INVALIDDATA (-0x41444e49)

enum AVCodecID { AV_CODEC_ID_H264 = 1, AV_CODEC_ID_AAC, AV_CODEC_ID_MP3 };
enum { AV_PIX_FMT_YUV420P = 0, AV_PIX_FMT_YUVJ420P = 12 };
enum { AVCOL_SPC_BT709 = 1, AVCOL_RANGE_JPEG = 2 };
enum { AV_SAMPLE_FMT_S16 = 1, AV_SAMPLE_FMT_FLT = 3, AV_SAMPLE_FMT_S16P = 6, AV_SAMPLE_FMT_FLTP = 8 };
enum { FF_THREAD_SLICE = 2 };

typedef struct AVRational { int num, den; } AVRational;
typedef struct AVCodec { enum AVCodecID id; const char *mime; } AVCodec;
typedef struct AVPacket { uint8_t *data; int size; int64_t pts, dts; } AVPacket;
typedef struct AVFrame {
	uint8_t *data[4]; int linesize[4]; uint8_t **extended_data;
	int width, height, format, nb_samples;
	int colorspace, color_range, color_primaries, color_trc;
	AVRational sample_aspect_ratio;
	int64_t pts, best_effort_timestamp;
	struct { int nb_channels; } ch_layout;
	uint8_t *mem;
} AVFrame;
typedef struct AVCodecContext {
	int thread_count, thread_type, width, height;   /* width, height: o tamanho pedido pelo jogo (o MediaCodec exige) */
	int sample_rate, channels, is_adts;
	uint8_t *extradata; int extradata_size;
	AVRational framerate;
	struct D3Dec *priv;
} AVCodecContext;

const AVCodec *avcodec_find_decoder(enum AVCodecID id);
AVCodecContext *avcodec_alloc_context3(const AVCodec *codec);
int avcodec_open2(AVCodecContext *c, const AVCodec *codec, void *opts);
void avcodec_free_context(AVCodecContext **c);
void avcodec_flush_buffers(AVCodecContext *c);
int avcodec_send_packet(AVCodecContext *c, const AVPacket *p);
int avcodec_receive_frame(AVCodecContext *c, AVFrame *f);
AVPacket *av_packet_alloc(void);
void av_packet_free(AVPacket **p);
void av_packet_unref(AVPacket *p);
AVFrame *av_frame_alloc(void);
void av_frame_free(AVFrame **f);
void av_frame_unref(AVFrame *f);
static inline void *av_mallocz(size_t n) { return calloc(1, n); }
#endif
