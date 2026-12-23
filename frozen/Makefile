.PHONY: test reproduce-eg001
test:
	python3 -B -m unittest discover -s tests -v

reproduce-eg001:
	@set -eu; f=$$(mktemp ./eg001.XXXXXXXX); \
	docker compose build lab; \
	docker compose run --rm -T lab > "$$f"; \
	echo "Capture: $$f"; \
	rc=0; python3 -B evidencegate.py replay --proposal examples/plan.json --capture "$$f" || rc=$$?; \
	test "$$rc" -eq 10; \
	python3 -B lab/check.py "$$f"

.PHONY: reproduce-pair
reproduce-pair:
	@set -eu; tmp=$$(mktemp -d ./egpair.XXXXXXXX); \
	docker compose build lab; \
	docker compose run --rm -T --entrypoint sh lab -ec 'python -B /lab/pair.py /tmp/result >&2; tar -C /tmp/result -cf - .' > "$$tmp/output.tar"; \
	tar -xf "$$tmp/output.tar" -C "$$tmp"; \
	echo "Capture: $$tmp"; python3 -B compare.py "$$tmp"
