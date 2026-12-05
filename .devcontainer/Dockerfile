FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm

# The base image ships a Yarn apt source whose signing key has expired, so
# `apt-get update` fails, and with it any dev container feature that installs
# packages (the SSH server, for one). This workshop doesn't use Yarn.
RUN rm -f /etc/apt/sources.list.d/yarn.list
