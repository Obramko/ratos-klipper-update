# The RatOS-like Debian 11 image plus what flashing needs: Node 20 for the
# configurator's server code, sudo, and libusb for Klipper's flash tools.
FROM node:20-bookworm AS node
FROM ratos-klipper-update-debian11
RUN apt-get -o Acquire::Check-Valid-Until=false update -qq \
	&& apt-get install -qq -y --no-install-recommends sudo libusb-1.0-0-dev \
		pkg-config python3-serial python3-greenlet python3-cffi procps >/dev/null
COPY --from=node /usr/local/bin/node /usr/local/bin/node
