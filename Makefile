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
