
PNG = org.png

all: org.dot
	dot -Tpng org.dot -o ${PNG}
	open ${PNG}


clean:
	rm ${PNG}


