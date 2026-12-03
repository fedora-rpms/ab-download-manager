SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
.ONESHELL:
.PHONY: srpm

spec ?= ab-download-manager.spec
outdir ?= .

srpm:
	missing=()
	for tool in rpmbuild rpmspec curl python3 tar zstd; do
		if ! command -v "$$tool" >/dev/null; then
			missing+=("/usr/bin/$$tool")
		fi
	done
	if (( $${#missing[@]} )); then
		dnf -y install "$${missing[@]}"
	fi
	mkdir -p -- "$(outdir)"
	workdir=$$(mktemp -d)
	trap 'rm -rf -- "$$workdir"' EXIT
	spec_path=$$(realpath -e -- "$(spec)")
	rpmspec -P --target x86_64 "$$spec_path" > "$$workdir/expanded.spec"
	python3 .copr/prepare-sources.py "$$spec_path" "$$workdir/expanded.spec" "$$workdir"
	rpmbuild -bs --target x86_64 \
		--define "_sourcedir $$workdir" \
		--define "_srcrpmdir $$(realpath -- "$(outdir)")" \
		"$$spec_path"
