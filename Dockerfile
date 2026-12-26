FROM python:3.13-slim
WORKDIR /study
COPY *.py *.md *.json *.in ./
COPY results/ results/
CMD ["sh", "-c", "python analyse.py && python sensitivity.py && python -m unittest -v && python build_viewer.py"]
