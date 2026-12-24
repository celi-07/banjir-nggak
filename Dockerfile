# The API with its dataset. Build from the project root: docker build -t banjir-nggak-api .
FROM eclipse-temurin:17-jdk AS build
WORKDIR /src
COPY api/pom.xml api/mvnw ./
COPY api/.mvn .mvn
RUN chmod +x mvnw && ./mvnw -q -B dependency:go-offline
COPY api/src src
# Tests run in GitHub Actions, where they can use the dataset and PostgreSQL.
RUN ./mvnw -q -B package -DskipTests && java -Djarmode=tools -jar target/api-*.jar extract --destination /app && mv /app/api-*.jar /app/app.jar

# A free host stops the API when it is quiet, so it has to start fast. This starts it once while building, which
# leaves a filled built-in database and an archive of the loaded classes.
FROM eclipse-temurin:17-jre AS warm
WORKDIR /app
COPY --from=build /app .
COPY data/processed data
COPY api/start.sh .
RUN sed -i 's/\r$//' start.sh && sh start.sh prepare

FROM eclipse-temurin:17-jre
RUN useradd --system app
WORKDIR /app
COPY --from=warm /app .
ENV PORT=8080
USER app
EXPOSE 8080
ENTRYPOINT ["sh", "start.sh"]
