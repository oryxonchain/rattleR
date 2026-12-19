PYTHON ?= python3

.PHONY: check check-offline check-kernel
check check-offline:
	$(PYTHON) tools/check_reference.py $(if $(filter check-offline,$@),--offline)
	$(PYTHON) tests/test_reference.py

check-kernel:
	$(PYTHON) tools/test_kernel.py
