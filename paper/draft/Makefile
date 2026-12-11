# make          regenerate numbers.tex, then build main.pdf (needs a TeX installation with acmart and latexmk)
# make numbers  only regenerate numbers.tex
all: numbers main.pdf

numbers:
	python3 gen-numbers.py

main.pdf: main.tex numbers.tex refs.bib $(wildcard sections/*.tex tables/*.tex)
	latexmk -pdf -interaction=nonstopmode main.tex

clean:
	latexmk -C main.tex

.PHONY: all numbers clean
