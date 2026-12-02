-- banco/schema.sql — criação do banco e das tabelas (padrão CTIoT)
-- Executar na VM, como administrador:  sudo mysql < banco/schema.sql
--
-- O usuário da aplicação é criado à parte (a senha não vai para o Git):
--   CREATE USER 'ctiot_app'@'localhost' IDENTIFIED BY '<senha>';
--   GRANT SELECT, INSERT ON ctiot.* TO 'ctiot_app'@'localhost';

CREATE DATABASE IF NOT EXISTS ctiot
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

USE ctiot;

-- Um registro por dispositivo (ESP32)
CREATE TABLE IF NOT EXISTS dispositivos (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    nome       VARCHAR(50) NOT NULL UNIQUE,
    projeto    VARCHAR(30) NOT NULL,
    criado_em  TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Uma linha por leitura de cada grandeza
CREATE TABLE IF NOT EXISTS leituras (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    dispositivo_id  INT         NOT NULL,
    grandeza        VARCHAR(30) NOT NULL,
    valor           DOUBLE      NOT NULL,
    recebido_em     DATETIME(3) NOT NULL,
    FOREIGN KEY (dispositivo_id) REFERENCES dispositivos(id),
    INDEX idx_consulta (dispositivo_id, grandeza, recebido_em)
);