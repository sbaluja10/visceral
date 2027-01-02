// Run from the Visceral checkout with go run examples/crawler.go < file.pdf.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"time"
)

const maxBytes = 32 << 20

func extractPages(ctx context.Context, pdf []byte) ([]string, error) {
	if len(pdf) > maxBytes {
		return nil, errors.New("PDF exceeds 32 MiB")
	}
	cmd := exec.CommandContext(ctx, "python3.12", "-IS", "examples/crawler.py")
	cmd.Stdin = bytes.NewReader(pdf)
	output, err := cmd.Output()
	if err != nil {
		return nil, fmt.Errorf("PDF extraction failed: %w", err)
	}
	var doc struct {
		Pages []string `json:"pages"`
	}
	if err := json.Unmarshal(output, &doc); err != nil || len(doc.Pages) == 0 {
		return nil, errors.New("invalid worker response")
	}
	return doc.Pages, nil
}

func run() error {
	pdf, err := io.ReadAll(io.LimitReader(os.Stdin, maxBytes+1))
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 40*time.Second)
	defer cancel()
	pages, err := extractPages(ctx, pdf)
	if err != nil {
		return err
	}
	for index, text := range pages {
		fmt.Println(index+1, text)
	}
	return nil
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
