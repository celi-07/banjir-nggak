# The API with its dataset. Build from the project root: docker build -t banjir-nggak-api .
FROM eclipse-temurin:17-jdk AS build
WORKDIR /src
COPY api/pom.xml api/mvnw ./
COPY api/.mvn .mvn
RUN chmod +x mvnw && ./mvnw -q -B dependency:go-offline
COPY api/src src
# Tests run in GitHub Actions, where they can use the dataset and PostgreSQL.
RUN ./mvnw -q -B package -DskipTests

FROM eclipse-temurin:17-jre
RUN useradd --system app
WORKDIR /app
COPY --from=build /src/target/api-*.jar app.jar
COPY data/processed data
ENV DATA_DIR=/app/data
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=50", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xss512k", "-jar", "app.jar"]
