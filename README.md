TO-DO:
1) Разбить код на модули
2) Вынести управление в .env
3) Добавить silence mode
4) Починить логгирование 

запускаем так:
```
docker run -v $(pwd)/data:/app/data -v $(pwd)/logs:/app/logs -v $(pwd)/config:/app/config --env-file .env olx-parser && echo "Готова выгрузка"| sudo telepipe
```
