package com.whiteeorangee.banjir;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class BanjirNggakApplication {

    public static void main(String[] args) {
        SpringApplication.run(BanjirNggakApplication.class, args);
    }
}
