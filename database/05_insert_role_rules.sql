-- Advanced Playmaker (id=1)

INSERT INTO role_rules (role_id, stat_name, minimum_value, weight)
VALUES
(1, 'passing', 75, 0.30),
(1, 'vision', 80, 0.25),
(1, 'first_touch', 75, 0.20),
(1, 'decision_making', 70, 0.15),
(1, 'dribbling', 70, 0.10);


-- Inverted Winger (id=2)

INSERT INTO role_rules (role_id, stat_name, minimum_value, weight)
VALUES
(2, 'dribbling', 80, 0.30),
(2, 'finishing', 70, 0.25),
(2, 'acceleration', 75, 0.20),
(2, 'shooting', 70, 0.15),
(2, 'vision', 65, 0.10);


-- Creative Winger (id=3)

INSERT INTO role_rules (role_id, stat_name, minimum_value, weight)
VALUES
(3, 'dribbling', 80, 0.30),
(3, 'crossing', 75, 0.25),
(3, 'key_passes', 60, 0.20),
(3, 'xa', 5, 0.15),
(3, 'vision', 75, 0.10);


-- Goal Scoring Winger (id=4)

INSERT INTO role_rules (role_id, stat_name, minimum_value, weight)
VALUES
(4, 'goals', 10, 0.35),
(4, 'xg', 7, 0.25),
(4, 'finishing', 75, 0.20),
(4, 'shooting', 75, 0.10),
(4, 'acceleration', 70, 0.10);


-- Box to Box Midfielder (id=5)

INSERT INTO role_rules (role_id, stat_name, minimum_value, weight)
VALUES
(5, 'stamina', 80, 0.30),
(5, 'passing', 70, 0.20),
(5, 'tackling', 65, 0.20),
(5, 'decision_making', 70, 0.15),
(5, 'leadership', 60, 0.15);


-- Ball Winning Midfielder (id=6)

INSERT INTO role_rules (role_id, stat_name, minimum_value, weight)
VALUES
(6, 'tackling', 80, 0.35),
(6, 'pressing', 75, 0.25),
(6, 'stamina', 75, 0.20),
(6, 'strength', 70, 0.10),
(6, 'positioning', 70, 0.10);