# Build scx_llm (BPF scheduler + userspace loader).
#
#   make                         build against the running kernel's BTF
#   make VMLINUX_BTF=/path/vmlinux   build against another kernel's BTF
#
# libbpf and bpftool are built from third_party/bpftool (see
# scripts/setup_deps.sh), so only clang, a C compiler, libelf and zlib are
# needed from the distribution.

ROOT        := $(abspath ..)
OUT         := $(abspath build)
BPFTOOL_SRC ?= $(ROOT)/third_party/bpftool
LIBBPF_SRC  := $(BPFTOOL_SRC)/libbpf/src
SCX_INC     := $(ROOT)/third_party/scx/include
VMLINUX_BTF ?= /sys/kernel/btf/vmlinux

CLANG ?= clang
CC    ?= cc
ARCH  := $(shell uname -m | sed -e 's/x86_64/x86/' -e 's/aarch64/arm64/' \
			-e 's/riscv64/riscv/' -e 's/ppc64le/powerpc/')

BPFTOOL  := $(OUT)/bpftool/bootstrap/bpftool
LIBBPF_A := $(OUT)/libbpf.a

# Let clang -target bpf find arch headers such as <asm/types.h>.
CLANG_BPF_SYS_INCLUDES := $(shell $(CLANG) -v -E - </dev/null 2>&1 \
	| sed -n '/<...> search starts here:/,/End of search list./{ s| \(/.*\)|-idirafter \1|p }')

BPF_CFLAGS := -g -O2 -target bpf -mcpu=v3 -mlittle-endian \
	-D__TARGET_ARCH_$(ARCH) -I$(OUT) -I$(SCX_INC) -I$(SCX_INC)/bpf-compat \
	$(CLANG_BPF_SYS_INCLUDES) -Wall -Wno-compare-distinct-pointer-types -Wno-macro-redefined

CFLAGS  ?= -g -O2
CFLAGS  += -Wall -I$(OUT) -I$(SCX_INC) -I.
LDLIBS  := -lelf -lz

.PHONY: all clean
all: $(OUT)/scx_llm

$(OUT):
	mkdir -p $@

$(LIBBPF_SRC)/Makefile:
	@echo "error: $(BPFTOOL_SRC) not found - run scripts/setup_deps.sh first" >&2
	@exit 1

$(LIBBPF_A): $(LIBBPF_SRC)/Makefile | $(OUT)
	$(MAKE) -C $(LIBBPF_SRC) BUILD_STATIC_ONLY=1 OBJDIR=$(OUT)/libbpf \
		DESTDIR=$(OUT) INCLUDEDIR= LIBDIR= UAPIDIR= install

$(BPFTOOL): $(LIBBPF_SRC)/Makefile | $(OUT)
	mkdir -p $(OUT)/bpftool
	$(MAKE) -C $(BPFTOOL_SRC)/src ARCH= CROSS_COMPILE= \
		OUTPUT=$(OUT)/bpftool/ bootstrap

$(OUT)/vmlinux.h: $(BPFTOOL) | $(OUT)
	$(BPFTOOL) btf dump file $(VMLINUX_BTF) format c > $@.tmp
	@grep -q "struct sched_ext_ops {" $@.tmp || { rm -f $@.tmp; \
		echo "error: $(VMLINUX_BTF) has no sched_ext types;" \
		     "this kernel was built without CONFIG_SCHED_CLASS_EXT" >&2; \
		exit 1; }
	mv $@.tmp $@

$(OUT)/scx_llm.bpf.o: scx_llm.bpf.c scx_llm.h $(OUT)/vmlinux.h $(LIBBPF_A)
	$(CLANG) $(BPF_CFLAGS) -c $< -o $@.tmp.o
	$(BPFTOOL) gen object $@ $@.tmp.o
	rm -f $@.tmp.o

$(OUT)/scx_llm.bpf.skel.h: $(OUT)/scx_llm.bpf.o
	$(BPFTOOL) gen skeleton $< name scx_llm > $@

$(OUT)/scx_llm: scx_llm.c scx_llm.h $(OUT)/scx_llm.bpf.skel.h $(LIBBPF_A)
	$(CC) $(CFLAGS) $< $(LIBBPF_A) $(LDLIBS) -o $@

clean:
	rm -rf $(OUT)
