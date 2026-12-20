PYTHON ?= python3

.PHONY: check check-offline check-kernel
check check-offline:
	$(PYTHON) tools/check_reference.py $(if $(filter check-offline,$@),--offline)
	$(PYTHON) tests/test_reference.py

check-kernel:
	$(PYTHON) tools/test_kernel.py

.PHONY: check-proof
check-proof:
	$(PYTHON) tests/test_rattle.py
	$(PYTHON) -u tools/check_rattle.py

.PHONY: check-repo
check-repo:
	$(PYTHON) tests/test_repository.py

.PHONY: check-cli check-native
check-cli:
	cargo test --locked --offline
	cargo build --locked --offline --bin rattleR
	$(PYTHON) tests/test_cli.py target/debug/rattleR
	$(PYTHON) tests/test_vectors.py target/debug/rattleR

check-native:
	$(PYTHON) tools/rattle_toolchain.py
	build/toolchain/bazel --batch --ignore_all_rc_files --host_jvm_args=-Xmx768m build \
		--jobs=1 --lockfile_mode=error --define=checked=off //native:rattleR
	$(PYTHON) tests/test_cli.py bazel-bin/native/rattleR
	$(PYTHON) tests/test_vectors.py bazel-bin/native/rattleR
