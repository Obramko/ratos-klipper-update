# Debian 11 like the RatOS 2.1 image: same git and bash for its scripts, same
# compilers (gcc-arm-none-eabi 8.3.1) for the firmware, same Python packages for
# the graphs. x86-64 instead of ARM.
FROM debian:bullseye-20260824-slim
# deb.debian.org has started to drop bullseye files: use the image's snapshot
RUN sed -i -e '/^deb /d' -e 's/^# deb /deb /' /etc/apt/sources.list \
	&& apt-get -o Acquire::Check-Valid-Until=false update -qq \
	&& apt-get install -qq -y --no-install-recommends git ca-certificates \
		make python3 python3-numpy python3-matplotlib \
		gcc g++ libc6-dev gcc-avr avr-libc \
		gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-arm-none-eabi \
		libstdc++-arm-none-eabi-newlib >/dev/null
RUN useradd -m pi
