#!/bin/bash
set -e

VERSION=$(cat VERSION)
BUILD_DIR="build/docker-autohosts-${VERSION}"

# 清理旧构建目录
rm -rf "$BUILD_DIR"

# 准备 DEBIAN 控制文件
mkdir -p "$BUILD_DIR/DEBIAN"
cp DEBIAN/control "$BUILD_DIR/DEBIAN/"
cp DEBIAN/postinst "$BUILD_DIR/DEBIAN/"
cp DEBIAN/postrm "$BUILD_DIR/DEBIAN/"

# 准备文件系统内容
mkdir -p "$BUILD_DIR/usr/bin"
cp src/docker-autohosts.py "$BUILD_DIR/usr/bin/docker-autohosts"
chmod 0755 "$BUILD_DIR/usr/bin/docker-autohosts"

mkdir -p "$BUILD_DIR/usr/lib/systemd/system"
cp DEBIAN/rootfs/usr/lib/systemd/system/docker-autohosts.service "$BUILD_DIR/usr/lib/systemd/system/"

# 打包
cd "$BUILD_DIR"
dpkg-deb --build . "../docker-autohosts-${VERSION}.deb"

echo "✅ Built: build/docker-autohosts-${VERSION}.deb"
ls -lh "../docker-autohosts-${VERSION}.deb"
