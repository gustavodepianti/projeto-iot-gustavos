-- banco/consultas.sql 
-- Parâmetros: as variáveis abaixo fazem o papel dos %s da API.
-- Horários: recebido_em é gravado no horário de Brasília (fuso da VM),
-- o mesmo que o NOW() do MySQL usa.

SET @dispositivo = 'esp32-gustavos';
SET @grandeza    = 'solo_pct';
SET @horas       = 24;


-- 1) Última leitura: todas as grandezas da mensagem mais recente
SELECT l.grandeza, l.valor, l.recebido_em
FROM leituras l
JOIN dispositivos d ON d.id = l.dispositivo_id
WHERE d.nome = @dispositivo
  AND l.recebido_em = (
      SELECT MAX(l2.recebido_em)
      FROM leituras l2
      WHERE l2.dispositivo_id = d.id
  );


-- 2) Período: leituras de uma grandeza nas últimas @horas horas
SELECT l.recebido_em, l.valor
FROM leituras l
JOIN dispositivos d ON d.id = l.dispositivo_id
WHERE d.nome = @dispositivo
  AND l.grandeza = @grandeza
  AND l.recebido_em >= NOW() - INTERVAL @horas HOUR
ORDER BY l.recebido_em;


-- 3) Resumo do período: quantidade, mínimo, máximo e média
SELECT COUNT(*)              AS leituras,
       MIN(l.valor)          AS minimo,
       MAX(l.valor)          AS maximo,
       ROUND(AVG(l.valor), 1) AS media
FROM leituras l
JOIN dispositivos d ON d.id = l.dispositivo_id
WHERE d.nome = @dispositivo
  AND l.grandeza = @grandeza
  AND l.recebido_em >= NOW() - INTERVAL @horas HOUR;


-- 4) Secagem: média de solo_pct em cada hora das últimas 48 h
--    e a variação em relação à hora anterior
WITH por_hora AS (
    SELECT CAST(DATE_FORMAT(l.recebido_em, '%Y-%m-%d %H:00:00') AS DATETIME) AS hora,
           AVG(l.valor) AS media
    FROM leituras l
    JOIN dispositivos d ON d.id = l.dispositivo_id
    WHERE d.nome = @dispositivo
      AND l.grandeza = 'solo_pct'
      AND l.recebido_em >= NOW() - INTERVAL 48 HOUR
    GROUP BY hora
)
SELECT hora,
       ROUND(media, 1)                                    AS media_pct,
       ROUND(media - LAG(media) OVER (ORDER BY hora), 1)  AS variacao
FROM por_hora
ORDER BY hora;


-- 5) Menor e maior percentual de cada dia da semana
SELECT DAYOFWEEK(l.recebido_em) AS dia_num,
       ELT(DAYOFWEEK(l.recebido_em),
           'domingo', 'segunda', 'terca', 'quarta',
           'quinta', 'sexta', 'sabado')            AS dia,
       MIN(l.valor)                                AS menor_pct,
       MAX(l.valor)                                AS maior_pct
FROM leituras l
JOIN dispositivos d ON d.id = l.dispositivo_id
WHERE d.nome = @dispositivo
  AND l.grandeza = 'solo_pct'
GROUP BY dia_num, dia
ORDER BY dia_num;


-- 6) Horários das regas: horas em que a média subiu mais de 10 pontos
WITH por_hora AS (
    SELECT CAST(DATE_FORMAT(l.recebido_em, '%Y-%m-%d %H:00:00') AS DATETIME) AS hora,
           AVG(l.valor) AS media
    FROM leituras l
    JOIN dispositivos d ON d.id = l.dispositivo_id
    WHERE d.nome = @dispositivo
      AND l.grandeza = 'solo_pct'
    GROUP BY hora
),
variacoes AS (
    SELECT hora,
           media,
           media - LAG(media) OVER (ORDER BY hora) AS variacao
    FROM por_hora
)
SELECT hora,
       ROUND(media, 1)    AS media_pct,
       ROUND(variacao, 1) AS variacao
FROM variacoes
WHERE variacao > 10
ORDER BY hora;