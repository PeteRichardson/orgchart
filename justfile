build:
    container build -t orgchart-web .

run: 
    container run --rm -p 8000:8000 orgchart-web